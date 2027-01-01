# app/routes/logs.py
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from app import cache
from app.database import get_collection
from app.filtros import filtro_logs
from app.models import PROTEGIDOS, LogBatch, LogCreate, LogResponse, LogUpdate
from app.privacidad import ocultar, ocultar_referencia
from app.repositorio import insertar, insertar_lote
from app.security import autorizar_servicio, require

router = APIRouter()


# ---------------------------------------------------------------------------
# Utilidad: serializar ObjectId → string para que Pydantic lo procese
# ---------------------------------------------------------------------------
def serialize_log(doc: dict) -> dict:
    """Publica el _id de Mongo como texto en "id". Modifica el dict y lo devuelve."""
    doc["id"] = str(doc.pop("_id"))
    return doc


def parse_object_id(log_id: str) -> ObjectId:
    """
    Intenta convertir el string del path a ObjectId.
    Lanza 400 si el formato es inválido (no son 24 hex chars).
    """
    try:
        return ObjectId(log_id)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="ID inválido — debe ser un ObjectId de MongoDB (24 caracteres hexadecimales)",
        ) from None


# ===========================================================================
# ADVERTENCIA DE ORDEN: /logs/traza/{correlation_id} DEBE declararse ANTES
# que /logs/{log_id}. Si va después, FastAPI interpreta "traza" como un ID
# y devuelve 400 en vez de enrutar al endpoint correcto.
# ===========================================================================


# ---------------------------------------------------------------------------
# GET /api/v1/logs/traza/{correlation_id}
# Reconstruye el flujo completo de una operación en orden cronológico.
# Es el endpoint más valioso para el negocio — une todos los eventos de una
# misma transacción vía correlation_id.
# ---------------------------------------------------------------------------
async def buscar_modificable(col, object_id: ObjectId, log_id: str) -> dict:
    """El log que se va a cambiar: 404 si no existe, 403 si su tipo está protegido."""
    log = await col.find_one({"_id": object_id})
    if not log:
        raise HTTPException(status_code=404, detail=f"Log {log_id} no encontrado")
    if log["type"] in PROTEGIDOS:
        raise HTTPException(status_code=403, detail=f"Los logs {', '.join(PROTEGIDOS)} no se modifican ni se borran")
    return log


async def dejar_rastro(col, accion: str, log: dict, campos: list[str]) -> None:
    """Todo cambio de un administrador queda en la cadena AUDIT antes de aplicarse."""
    await insertar(col, LogCreate(
        type="AUDIT", severity="WARNING", service="nexlog-api", user_id="admin",
        correlation_id=log["correlation_id"][:200],
        detail={"accion": accion, "log_id": str(log["_id"]), "tipo": log["type"], "campos": campos},
    ))


@router.post("/logs/batch", status_code=201)
async def crear_lote(lote: LogBatch, duenio: str | None = Depends(require("write"))):
    """Registra hasta 1000 eventos. Si uno no es válido, no se guarda ninguno."""
    autorizar_servicio(duenio, (log.service for log in lote.logs))
    return {"insertados": await insertar_lote(get_collection(), lote.logs)}


@router.get("/logs/traza/{correlation_id:path}", dependencies=[Depends(require("read"))])
async def obtener_traza(correlation_id: str):
    col = get_collection()

    # Motor: find() es síncrono, devuelve cursor. sort() se encadena, to_list() es async.
    filtro = {"correlation_id": ocultar_referencia(correlation_id)}
    cursor = col.find(filtro).sort("timestamp", 1)
    logs = await cursor.to_list(length=1000)

    if not logs:
        raise HTTPException(
            status_code=404,
            detail=f"No se encontraron logs para correlation_id: {correlation_id}",
        )

    return {
        "correlation_id": correlation_id,
        # Puede haber más de los 1000 que se devuelven
        "total_eventos": await col.count_documents(filtro),
        "flujo": [serialize_log(log) for log in logs],
    }


# ---------------------------------------------------------------------------
# POST /api/v1/logs
# Crea un nuevo log. Calcula timestamp y expires_at internamente.
# El cliente NUNCA envía esos campos — la API los gestiona.
# ---------------------------------------------------------------------------
@router.post("/logs", response_model=LogResponse, status_code=201)
async def crear_log(log: LogCreate, duenio: str | None = Depends(require("write"))):
    autorizar_servicio(duenio, [log.service])
    col = get_collection()
    resultado = await insertar(col, log)
    creado = await col.find_one({"_id": resultado.inserted_id})
    return LogResponse(**serialize_log(creado))


# ---------------------------------------------------------------------------
# GET /api/v1/logs
# Lista logs con 7 filtros opcionales y paginación.
# Sin filtros devuelve todos los logs (paginados).
# Límite máximo: 100 docs por página para proteger la API.
# ---------------------------------------------------------------------------
def crear_cursor(doc: dict) -> str:
    """Dónde terminó la página: fecha en milisegundos e id, que desempata."""
    return f"{round(doc['timestamp'].timestamp() * 1000)}_{doc['_id']}"


def despues_de(cursor: str) -> dict:
    try:
        milisegundos, oid = cursor.split("_")
        fecha = datetime.fromtimestamp(int(milisegundos) / 1000, timezone.utc)
        ultimo = ObjectId(oid)
    except Exception:
        raise HTTPException(status_code=400, detail="Cursor inválido") from None
    return {"$or": [{"timestamp": {"$lt": fecha}}, {"timestamp": fecha, "_id": {"$lt": ultimo}}]}


@router.get("/logs", dependencies=[Depends(require("read"))])
async def listar_logs(
    query: dict = Depends(filtro_logs),
    limit: int  = Query(20, ge=1, le=100, description="Documentos por página (máx 100)"),
    skip:  int  = Query(0, ge=0, le=100_000, description="Documentos a saltar para paginación"),
    cursor: str | None = Query(None, description="El campo siguiente de la página anterior"),
):
    col = get_collection()

    total = await cache.recordar(f"total:{query}", lambda: col.count_documents(query))
    # Con cursor se salta directo por el índice, sin recorrer las páginas anteriores
    filtro = {"$and": [query, despues_de(cursor)]} if cursor else query
    consulta = col.find(filtro).sort([("timestamp", -1), ("_id", -1)])
    # Se pide uno de más para saber si queda otra página
    logs = await consulta.skip(0 if cursor else skip).limit(limit + 1).to_list(length=limit + 1)
    siguiente = crear_cursor(logs[limit - 1]) if len(logs) > limit else None

    return {
        "total": total,
        "skip":  skip,
        "limit": limit,
        "siguiente": siguiente,
        "data":  [serialize_log(log) for log in logs[:limit]],
    }


# ---------------------------------------------------------------------------
# GET /api/v1/logs/{log_id}
# Detalle de un log por su _id de MongoDB.
# 400 si el ID no tiene formato ObjectId. 404 si no existe.
# ---------------------------------------------------------------------------
@router.get("/logs/{log_id}", response_model=LogResponse, dependencies=[Depends(require("read"))])
async def obtener_log(log_id: str):
    col = get_collection()
    object_id = parse_object_id(log_id)

    log = await col.find_one({"_id": object_id})
    if not log:
        raise HTTPException(status_code=404, detail=f"Log {log_id} no encontrado")

    return LogResponse(**serialize_log(log))


# ---------------------------------------------------------------------------
# PUT /api/v1/logs/{log_id}
# Actualiza severity y/o detail. Los demás campos son inmutables.
# 400 si no se enviaron campos. 404 si no existe.
# ---------------------------------------------------------------------------
@router.put("/logs/{log_id}", response_model=LogResponse, dependencies=[Depends(require("admin"))])
async def actualizar_log(log_id: str, update: LogUpdate):
    col = get_collection()
    object_id = parse_object_id(log_id)

    # Solo actualizar los campos que llegaron con valor (excluir None)
    campos = {k: v for k, v in update.model_dump().items() if v is not None}
    if "detail" in campos:
        campos["detail"] = ocultar(campos["detail"])

    if not campos:
        raise HTTPException(
            status_code=400,
            detail="No se enviaron campos para actualizar. Envía 'severity', 'detail' o ambos.",
        )

    await dejar_rastro(col, "modificar", await buscar_modificable(col, object_id, log_id), sorted(campos))
    resultado = await col.find_one_and_update(
        {"_id": object_id, "type": {"$nin": list(PROTEGIDOS)}},
        {"$set": campos},
        return_document=True,  # devuelve el documento ya actualizado
    )

    if not resultado:
        raise HTTPException(status_code=404, detail=f"Log {log_id} no encontrado")
    cache.olvidar()

    return LogResponse(**serialize_log(resultado))


# ---------------------------------------------------------------------------
# DELETE /api/v1/logs/{log_id}
# Elimina un log por su _id. 204 si se eliminó. 404 si no existía.
# 204 No Content es el código correcto para DELETE exitoso.
# ---------------------------------------------------------------------------
@router.delete("/logs/{log_id}", status_code=204, dependencies=[Depends(require("admin"))])
async def eliminar_log(log_id: str):
    col = get_collection()
    object_id = parse_object_id(log_id)

    await dejar_rastro(col, "borrar", await buscar_modificable(col, object_id, log_id), [])
    await col.delete_one({"_id": object_id, "type": {"$nin": list(PROTEGIDOS)}})
    cache.olvidar()

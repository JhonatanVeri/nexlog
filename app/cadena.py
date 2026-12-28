"""
Cadena de sellos para los logs inmutables (AUDIT y TRANSACTION).

Cada evento guarda su posición (`seq`), el sello del anterior y un HMAC-SHA256 de
su contenido. Cambiar o borrar un evento intermedio directamente en la base rompe
la cadena. Como la clave no está en la base, tampoco se puede recalcular.

Además, una colección aparte guarda por tipo la punta de la cadena, también
sellada: el último evento y desde qué posición empieza cada día de vencimiento.
Con eso se distingue lo que borró la retención (ya venció) de lo que borró alguien
por el principio o por el final.

Hay una cadena por tipo: cada tipo tiene una sola retención, así que el TTL solo
recorta por el extremo antiguo. Límites: no se detecta que se borren a la vez los
eventos y su punta, ni que se restaure una copia anterior de ambos; para eso hay
que anotar `ultimo_sello` fuera de la base.
"""

import hashlib
import hmac
import json
import os
from datetime import datetime, timezone

_CAMPOS = ("type", "severity", "service", "correlation_id", "user_id", "detail", "seq", "prev_hash")


def _milisegundos(fecha: datetime) -> int:
    # MongoDB guarda milisegundos y devuelve las fechas sin zona (en UTC).
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=timezone.utc)
    return int(fecha.timestamp()) * 1000 + fecha.microsecond // 1000


def _utc(fecha: datetime) -> datetime:
    return fecha.replace(tzinfo=timezone.utc) if fecha.tzinfo is None else fecha.astimezone(timezone.utc)


def _firmar(contenido: dict) -> str:
    clave = os.getenv("NEXLOG_CHAIN_KEY", "")
    if not clave:
        raise RuntimeError("Falta NEXLOG_CHAIN_KEY: no se pueden sellar logs inmutables")
    texto = json.dumps(contenido, sort_keys=True, ensure_ascii=False, default=str)
    return hmac.new(clave.encode(), texto.encode(), hashlib.sha256).hexdigest()


def _sello(doc: dict) -> str:
    contenido = {c: doc[c] for c in _CAMPOS}
    contenido["timestamp"] = _milisegundos(doc["timestamp"])
    contenido["expires_at"] = _milisegundos(doc["expires_at"])
    return _firmar(contenido)


def _sello_punta(punta: dict) -> str:
    return _firmar({
        "punta": punta["_id"], "seq": punta["seq"], "hash": punta["hash"],
        "expires_at": _milisegundos(punta["expires_at"]), "dias": punta["dias"],
    })


def punta_valida(punta: dict) -> bool:
    return hmac.compare_digest(punta["sello"], _sello_punta(punta))


def avanzar(punta: dict | None, tipo: str, docs: list[dict]) -> dict:
    """Devuelve la punta después de sumar `docs`, ordenados por `seq`."""
    hoy = datetime.now(timezone.utc).date().isoformat()
    dias = dict(punta["dias"]) if punta else {}
    for doc in docs:
        dia = _utc(doc["expires_at"]).date().isoformat()
        dias[dia] = min(dias.get(dia, doc["seq"]), doc["seq"])
    ultimo = docs[-1]
    nueva = {
        "_id": tipo, "seq": ultimo["seq"], "hash": ultimo["hash"], "expires_at": ultimo["expires_at"],
        # Los días ya vencidos no prueban nada: la retención pudo borrar esos eventos
        "dias": sorted([d, s] for d, s in dias.items() if d > hoy),
    }
    nueva["sello"] = _sello_punta(nueva)
    return nueva


def _sello_legado(tipo: str, ids: list[str]) -> str:
    return _firmar({"sin_sello": tipo, "ids": ids})


def legado(tipo: str, ids: list) -> dict:
    """Registro sellado de los eventos sin sello que ya existían antes de encadenar."""
    textos = sorted(str(i) for i in ids)
    return {"_id": f"{tipo}:sin_sello", "ids": textos, "sello": _sello_legado(tipo, textos)}


def puntas_de(col):
    """Colección donde se guardan las puntas de las cadenas de `col`."""
    return col.database[f"{col.name}_puntas"]


def contenido_valido(doc: dict) -> bool:
    return hmac.compare_digest(doc["hash"], _sello(doc))


def sellar(doc: dict, anterior: dict | None) -> dict:
    """Devuelve el documento encadenado después de `anterior`."""
    anterior = anterior or {}
    sellado = {**doc, "seq": anterior.get("seq", 0) + 1, "prev_hash": anterior.get("hash", "")}
    sellado["hash"] = _sello(sellado)
    return sellado


async def recorrer(col, tipo: str) -> tuple:
    """Recorre los eventos presentes: (revisados, primero, último, problema)."""
    revisados, primero, anterior, problema = 0, None, None, None
    async for doc in col.find({"type": tipo, "seq": {"$exists": True}}).sort("seq", 1):
        if anterior and doc["seq"] != anterior["seq"] + 1:
            problema = f"Falta al menos un evento antes de la posición {doc['seq']}"
        elif anterior and doc["prev_hash"] != anterior["hash"]:
            problema = f"La posición {doc['seq']} no enlaza con la anterior"
        elif not contenido_valido(doc):
            problema = f"El contenido de la posición {doc['seq']} fue alterado"
        if problema:
            break
        revisados, anterior = revisados + 1, doc
        primero = primero or doc
    return revisados, primero, anterior, problema


async def _extremos(col, tipo: str, punta: dict | None, primero: dict | None, ultimo: dict | None) -> str | None:
    """Compara los extremos de la cadena con la punta guardada."""
    if punta is None:
        return "No hay registro del último sello: ejecute python -m app.anclar" if ultimo else None
    if not punta_valida(punta):
        return "El registro del último sello fue alterado"
    ahora = datetime.now(timezone.utc)
    hoy = ahora.date().isoformat()
    desde = primero["seq"] if primero else punta["seq"] + 1
    if any(dia > hoy and seq < desde for dia, seq in punta["dias"]):
        return "Faltan eventos antiguos que aún no habían vencido"
    if (ultimo["seq"] if ultimo else 0) < punta["seq"] and _utc(punta["expires_at"]) > ahora:
        return "Faltan los eventos más recientes"
    en_punta = await col.find_one({"type": tipo, "seq": punta["seq"]})
    if en_punta and en_punta["hash"] != punta["hash"]:
        return f"La posición {punta['seq']} no coincide con el último sello registrado"
    return None


async def sin_sellar(col, tipo: str) -> list:
    """Identificadores de los eventos de un tipo inmutable que no tienen sello."""
    return [d["_id"] async for d in col.find({"type": tipo, "seq": {"$exists": False}}, {"_id": 1})]


async def _sin_registrar(col, tipo: str, ids: list) -> str | None:
    """Un evento sin sello solo vale si ya estaba registrado al anclar."""
    registro = await puntas_de(col).find_one({"_id": f"{tipo}:sin_sello"})
    conocidos = set()
    if registro:
        if not hmac.compare_digest(registro["sello"], _sello_legado(tipo, registro["ids"])):
            return "El registro de eventos sin sello fue alterado"
        conocidos = set(registro["ids"])
    nuevos = sum(str(i) not in conocidos for i in ids)
    return f"Hay {nuevos} evento(s) sin sello que no estaban registrados" if nuevos else None


async def verificar(col, tipo: str) -> dict:
    """Comprueba la cadena de un tipo y señala el primer problema."""
    # La punta se lee antes: lo que se escriba durante el recorrido queda por delante de ella
    punta = await puntas_de(col).find_one({"_id": tipo})
    revisados, primero, ultimo, problema = await recorrer(col, tipo)
    if problema is None:
        problema = await _extremos(col, tipo, punta, primero, ultimo)
    ids_sin_sello = await sin_sellar(col, tipo)
    if problema is None and ids_sin_sello:
        problema = await _sin_registrar(col, tipo, ids_sin_sello)
    return {
        "tipo": tipo,
        "integra": problema is None,
        "revisados": revisados,
        "sin_sello": len(ids_sin_sello),
        "problema": problema,
        "ultimo_sello": ultimo["hash"] if ultimo else None,
    }

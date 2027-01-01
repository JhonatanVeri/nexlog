"""Escritura de eventos: fechas y retención las pone el servidor, y los inmutables se sellan."""

import asyncio
from datetime import datetime, timezone

from pymongo.errors import BulkWriteError, DuplicateKeyError

from app import cache
from app.cadena import avanzar, contenido_valido, punta_valida, puntas_de, sellar
from app.models import INMUTABLES, RETENTION, LogCreate
from app.privacidad import ocultar, ocultar_referencia

_turno = asyncio.Lock()


def documento_de(log: LogCreate, ahora: datetime) -> dict:
    """Arma el documento a guardar, ya sin datos sensibles."""
    ahora = ahora.replace(microsecond=ahora.microsecond // 1000 * 1000)
    return {
        "type": log.type,
        "severity": log.severity,
        "timestamp": ahora,
        "service": ocultar(log.service),
        "correlation_id": ocultar_referencia(log.correlation_id),
        "user_id": ocultar(log.user_id),
        "expires_at": ahora + RETENTION[log.type],
        "detail": ocultar(log.detail),
    }


async def _anotar_punta(col, tipo: str, primer_seq: int):
    """Pone la punta al día. Si falta y la cadena ya existía, no la inventa."""
    puntas = puntas_de(col)
    for _ in range(5):
        punta = await puntas.find_one({"_id": tipo})
        if punta is None and primer_seq != 1:
            return
        if punta and not punta_valida(punta):
            return  # se deja como está para que la verificación lo señale
        desde = punta["seq"] if punta else 0
        cursor = col.find({"type": tipo, "seq": {"$gt": desde}}).sort("seq", 1)
        nuevos = [doc async for doc in cursor if contenido_valido(doc)]
        if not nuevos:
            return
        nueva = avanzar(punta, tipo, nuevos)
        if punta:
            if (await puntas.replace_one({"_id": tipo, "seq": desde}, nueva)).matched_count:
                return
        else:
            try:
                await puntas.insert_one(nueva)
                return
            except DuplicateKeyError:
                continue


async def _insertar_sellados(col, tipo: str, docs: list[dict]):
    """Encadena y guarda varios eventos del mismo tipo leyendo la punta de la cadena una sola vez."""
    # El candado ordena las escrituras de este proceso; el índice único (type, seq)
    # cubre el caso de varios procesos, y entonces se reintenta con lo que falte.
    async with _turno:
        for _ in range(5):
            anterior = await col.find_one({"type": tipo, "seq": {"$exists": True}}, sort=[("seq", -1)])
            punta = await puntas_de(col).find_one({"_id": tipo})
            # Si borraron los últimos eventos, se sigue desde la punta y el hueco queda a la vista
            if punta and punta_valida(punta) and punta["seq"] > (anterior or {}).get("seq", 0):
                anterior = {"seq": punta["seq"], "hash": punta["hash"]}
            sellados = []
            for doc in docs:
                anterior = sellar(doc, anterior)
                sellados.append(anterior)
            try:
                if len(sellados) == 1:
                    resultado = await col.insert_one(sellados[0])
                else:
                    resultado = await col.insert_many(sellados, ordered=True)
                await _anotar_punta(col, tipo, sellados[0]["seq"])
                return resultado
            except DuplicateKeyError:
                continue
            except BulkWriteError as error:
                if any(e["code"] != 11000 for e in error.details["writeErrors"]):
                    raise
                docs = docs[error.details["nInserted"]:]
    raise RuntimeError("No se pudo encadenar el evento tras varios intentos")


async def insertar(col, log: LogCreate):
    """Guarda un evento y devuelve el resultado de MongoDB."""
    doc = documento_de(log, datetime.now(timezone.utc))
    cache.olvidar()
    if log.type in INMUTABLES:
        return await _insertar_sellados(col, log.type, [doc])
    return await col.insert_one(doc)


async def insertar_lote(col, logs: list[LogCreate]) -> int:
    """Guarda un lote y devuelve cuántos eventos entraron."""
    ahora = datetime.now(timezone.utc)
    libres = [documento_de(log, ahora) for log in logs if log.type not in INMUTABLES]
    if libres:
        await col.insert_many(libres, ordered=False)
    for tipo in INMUTABLES:
        docs = [documento_de(log, ahora) for log in logs if log.type == tipo]
        if docs:
            await _insertar_sellados(col, tipo, docs)
    cache.olvidar()
    return len(logs)

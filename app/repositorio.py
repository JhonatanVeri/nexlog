"""Escritura de eventos: fechas y retención las pone el servidor, y los inmutables se sellan."""

import asyncio
from datetime import datetime, timezone

from pymongo.errors import BulkWriteError, DuplicateKeyError

from app.cadena import sellar
from app.models import INMUTABLES, RETENTION, LogCreate
from app.privacidad import ocultar

_turno = asyncio.Lock()


def documento_de(log: LogCreate, ahora: datetime) -> dict:
    """Arma el documento a guardar, ya sin datos sensibles."""
    ahora = ahora.replace(microsecond=ahora.microsecond // 1000 * 1000)
    return {
        "type": log.type,
        "severity": log.severity,
        "timestamp": ahora,
        "service": log.service,
        "correlation_id": log.correlation_id,
        "user_id": log.user_id,
        "expires_at": ahora + RETENTION[log.type],
        "detail": ocultar(log.detail),
    }


async def _insertar_sellados(col, tipo: str, docs: list[dict]):
    """Encadena y guarda varios eventos del mismo tipo leyendo la punta de la cadena una sola vez."""
    # El candado ordena las escrituras de este proceso; el índice único (type, seq)
    # cubre el caso de varios procesos, y entonces se reintenta con lo que falte.
    async with _turno:
        for _ in range(5):
            anterior = await col.find_one({"type": tipo, "seq": {"$exists": True}}, sort=[("seq", -1)])
            sellados = []
            for doc in docs:
                anterior = sellar(doc, anterior)
                sellados.append(anterior)
            try:
                if len(sellados) == 1:
                    return await col.insert_one(sellados[0])
                return await col.insert_many(sellados, ordered=True)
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
    return len(logs)

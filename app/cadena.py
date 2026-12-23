"""
Cadena de sellos para los logs inmutables (AUDIT y TRANSACTION).

Cada evento guarda su posición (`seq`), el sello del anterior y un HMAC-SHA256 de
su contenido. Cambiar o borrar un evento intermedio directamente en la base rompe
la cadena. Como la clave no está en la base, tampoco se puede recalcular.

Hay una cadena por tipo: cada tipo tiene una sola retención, así que el TTL solo
recorta por el extremo antiguo. Límite conocido: no se detecta que se borren los
eventos más antiguos o los más recientes; para eso habría que guardar el último
sello fuera de la base.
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


def _sello(doc: dict) -> str:
    clave = os.getenv("NEXLOG_CHAIN_KEY", "")
    if not clave:
        raise RuntimeError("Falta NEXLOG_CHAIN_KEY: no se pueden sellar logs inmutables")
    contenido = {c: doc[c] for c in _CAMPOS}
    contenido["timestamp"] = _milisegundos(doc["timestamp"])
    contenido["expires_at"] = _milisegundos(doc["expires_at"])
    texto = json.dumps(contenido, sort_keys=True, ensure_ascii=False, default=str)
    return hmac.new(clave.encode(), texto.encode(), hashlib.sha256).hexdigest()


def sellar(doc: dict, anterior: dict | None) -> dict:
    """Devuelve el documento encadenado después de `anterior`."""
    anterior = anterior or {}
    sellado = {**doc, "seq": anterior.get("seq", 0) + 1, "prev_hash": anterior.get("hash", "")}
    sellado["hash"] = _sello(sellado)
    return sellado


async def verificar(col, tipo: str) -> dict:
    """Recorre la cadena de un tipo y señala el primer evento que no cuadra."""
    revisados, anterior, problema = 0, None, None
    async for doc in col.find({"type": tipo, "seq": {"$exists": True}}).sort("seq", 1):
        if anterior and doc["seq"] != anterior["seq"] + 1:
            problema = f"Falta al menos un evento antes de la posición {doc['seq']}"
        elif anterior and doc["prev_hash"] != anterior["hash"]:
            problema = f"La posición {doc['seq']} no enlaza con la anterior"
        elif not hmac.compare_digest(doc["hash"], _sello(doc)):
            problema = f"El contenido de la posición {doc['seq']} fue alterado"
        if problema:
            break
        revisados, anterior = revisados + 1, doc
    return {
        "tipo": tipo,
        "integra": problema is None,
        "revisados": revisados,
        "sin_sello": await col.count_documents({"type": tipo, "seq": {"$exists": False}}),
        "problema": problema,
        "ultimo_sello": anterior["hash"] if anterior else None,
    }

"""Estado de la plataforma: API, base de datos y última señal de cada servicio."""

import os
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from app.database import get_collection
from app.security import require

router = APIRouter()

_INICIO = datetime.now(timezone.utc)


@router.get("/sistema", dependencies=[Depends(require("read"))])
async def estado():
    col = get_collection()
    antes = time.perf_counter()
    await col.database.command("ping")
    latencia = (time.perf_counter() - antes) * 1000
    tamano = await col.database.command("dbStats")

    hace_un_dia = datetime.now(timezone.utc) - timedelta(days=1)
    reciente = {"$gte": ["$timestamp", hace_un_dia]}
    hace_una_semana = datetime.now(timezone.utc) - timedelta(days=7)
    servicios = await col.aggregate([
        # Solo la última semana: recorrer toda la colección cada 30 s no escala
        {"$match": {"timestamp": {"$gte": hace_una_semana}}},
        {"$group": {
            "_id": "$service",
            "ultimo": {"$max": "$timestamp"},
            "eventos": {"$sum": {"$cond": [reciente, 1, 0]}},
            "errores": {"$sum": {"$cond": [
                {"$and": [reciente, {"$in": ["$severity", ["ERROR", "CRITICAL"]]}]}, 1, 0]}},
        }},
        {"$sort": {"ultimo": -1}},
    ]).to_list(length=200)

    return {
        # Render define RENDER_GIT_COMMIT; en Docker se pasa como argumento de compilación.
        "version": (os.getenv("RENDER_GIT_COMMIT") or os.getenv("NEXLOG_COMMIT") or "")[:7] or None,
        "activo_desde": _INICIO.isoformat(),
        "webhook": bool(os.getenv("NEXLOG_ALERT_WEBHOOK")),
        "base": {
            "latencia_ms": round(latencia, 1),
            "eventos": await col.estimated_document_count(),
            "bytes": int(tamano.get("dataSize", 0) + tamano.get("indexSize", 0)),
        },
        "servicios": [
            {"nombre": s["_id"], "ultimo": s["ultimo"], "eventos_24h": s["eventos"], "errores_24h": s["errores"]}
            for s in servicios
        ],
    }

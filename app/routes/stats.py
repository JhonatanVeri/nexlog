"""Estadísticas agregadas para el panel."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query

from app.database import get_collection
from app.security import require

router = APIRouter()

_GRAVES = ["ERROR", "CRITICAL"]


def _contar_por(campo: str) -> list[dict]:
    return [{"$group": {"_id": f"${campo}", "total": {"$sum": 1}}}, {"$sort": {"total": -1, "_id": 1}}]


@router.get("/stats", dependencies=[Depends(require("read"))])
async def estadisticas(days: int = Query(30, ge=1, le=365, description="Ventana en días")):
    """Totales por tipo y severidad, servicios con más errores y volumen diario."""
    desde = datetime.now(timezone.utc) - timedelta(days=days)
    pipeline = [
        {"$match": {"timestamp": {"$gte": desde}}},
        {"$facet": {
            "por_tipo": _contar_por("type"),
            "por_severidad": _contar_por("severity"),
            "errores_por_servicio": [
                {"$match": {"severity": {"$in": _GRAVES}}}, *_contar_por("service"), {"$limit": 8},
            ],
            "por_dia": [
                {"$group": {
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}},
                    "total": {"$sum": 1},
                    "errores": {"$sum": {"$cond": [{"$in": ["$severity", _GRAVES]}, 1, 0]}},
                }},
                {"$sort": {"_id": 1}},
            ],
        }},
    ]
    facetas = (await get_collection().aggregate(pipeline).to_list(length=1))[0]

    def pares(filas):
        return [{"nombre": f["_id"], "total": f["total"]} for f in filas]

    return {
        "days": days,
        "total": sum(f["total"] for f in facetas["por_tipo"]),
        "por_tipo": pares(facetas["por_tipo"]),
        "por_severidad": pares(facetas["por_severidad"]),
        "errores_por_servicio": pares(facetas["errores_por_servicio"]),
        "por_dia": [{"dia": f["_id"], "total": f["total"], "errores": f["errores"]} for f in facetas["por_dia"]],
    }

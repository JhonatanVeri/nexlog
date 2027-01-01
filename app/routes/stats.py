"""Estadísticas agregadas para el panel."""

import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query

from app import cache
from app.database import get_collection
from app.security import require

router = APIRouter()

_GRAVES = ["ERROR", "CRITICAL"]


def _contar_por(campo: str) -> list[dict]:
    return [{"$group": {"_id": f"${campo}", "total": {"$sum": 1}}}, {"$sort": {"total": -1, "_id": 1}}]


def _rellenar(filas: list[dict], desde: datetime, days: int) -> list[dict]:
    """Un punto por día, también los que no tuvieron eventos."""
    por_dia = {f["_id"]: f for f in filas}
    dias = ((desde.date() + timedelta(days=i)).isoformat() for i in range(days))
    vacio = {"total": 0, "errores": 0}
    return [{"dia": d, "total": por_dia.get(d, vacio)["total"], "errores": por_dia.get(d, vacio)["errores"]} for d in dias]


@router.get("/stats", dependencies=[Depends(require("read"))])
async def estadisticas(days: int = Query(30, ge=1, le=365, description="Ventana en días")):
    """Totales por tipo y severidad, servicios con más errores y volumen diario."""
    zona = os.getenv("NEXLOG_TIMEZONE") or "America/Bogota"
    hoy = datetime.now(ZoneInfo(zona))
    # "Últimos N días" son días de calendario completos en la zona de quien mira
    desde = (hoy - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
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
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp", "timezone": zona}},
                    "total": {"$sum": 1},
                    "errores": {"$sum": {"$cond": [{"$in": ["$severity", _GRAVES]}, 1, 0]}},
                }},
                {"$sort": {"_id": 1}},
            ],
        }},
    ]
    async def agregar():
        return (await get_collection().aggregate(pipeline).to_list(length=1))[0]

    facetas = await cache.recordar(f"stats:{zona}:{desde.date()}:{days}", agregar)

    def pares(filas):
        return [{"nombre": f["_id"], "total": f["total"]} for f in filas]

    return {
        "days": days,
        "total": sum(f["total"] for f in facetas["por_tipo"]),
        "por_tipo": pares(facetas["por_tipo"]),
        "por_severidad": pares(facetas["por_severidad"]),
        "errores_por_servicio": pares(facetas["errores_por_servicio"]),
        "por_dia": _rellenar(facetas["por_dia"], desde, days),
    }

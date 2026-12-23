"""Alertas activas y verificación de integridad de los logs inmutables."""

from fastapi import APIRouter, Depends, Query

from app.alertas import evaluar
from app.cadena import verificar
from app.database import get_collection
from app.models import INMUTABLES
from app.security import require

router = APIRouter(dependencies=[Depends(require("read"))])


@router.get("/alertas")
async def alertas(minutes: int = Query(1440, ge=5, le=10080, description="Ventana en minutos")):
    """Usuarios con muchos eventos de seguridad y servicios con muchos errores."""
    return {"minutes": minutes, "alertas": await evaluar(get_collection(), minutes)}


@router.get("/auditoria/verificar")
async def verificar_cadenas():
    """Comprueba que nadie haya alterado los logs AUDIT y TRANSACTION en la base."""
    col = get_collection()
    cadenas = [await verificar(col, tipo) for tipo in INMUTABLES]
    return {"integra": all(c["integra"] for c in cadenas), "cadenas": cadenas}

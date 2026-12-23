"""Descarga en CSV de los logs que cumplen los filtros del explorador."""

import csv
import io
import json
from datetime import timezone

from fastapi import APIRouter, Depends, Response

from app.database import get_collection
from app.filtros import filtro_logs
from app.security import require

router = APIRouter()

MAXIMO = 10_000
_COLUMNAS = ["timestamp", "type", "severity", "service", "user_id", "correlation_id", "detail"]


def _celda(valor) -> str:
    """Evita que una hoja de cálculo ejecute como fórmula un texto que venga de un log."""
    texto = str(valor)
    return f"'{texto}" if texto.startswith(("=", "+", "-", "@", "\t", "\r")) else texto


@router.get("/logs/exportar", dependencies=[Depends(require("read"))])
async def exportar(filtro: dict = Depends(filtro_logs)):
    """Hasta 10.000 eventos, los más recientes primero. X-Total indica cuántos cumplían el filtro."""
    col = get_collection()
    total = await col.count_documents(filtro)
    docs = await col.find(filtro).sort("timestamp", -1).limit(MAXIMO).to_list(length=MAXIMO)

    salida = io.StringIO()
    # Punto y coma: es el separador que espera Excel con configuración regional de Colombia.
    escritor = csv.writer(salida, delimiter=";")
    escritor.writerow(_COLUMNAS)
    for doc in docs:
        doc["timestamp"] = doc["timestamp"].replace(tzinfo=timezone.utc).isoformat()
        doc["detail"] = json.dumps(doc.get("detail", {}), ensure_ascii=False, default=str)
        escritor.writerow(_celda(doc.get(c, "")) for c in _COLUMNAS)

    return Response(
        "\ufeff" + salida.getvalue(),  # la marca BOM hace que Excel respete las tildes
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="nexlog.csv"', "X-Total": str(total)},
    )

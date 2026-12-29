"""Filtros de búsqueda de logs, compartidos por el listado y la exportación."""

from datetime import datetime
from typing import Optional

from fastapi import Query

from app.privacidad import ocultar, ocultar_referencia


def filtro_logs(
    type:           Optional[str]      = Query(None, description="AUTH, TRANSACTION, SECURITY, ERROR, AUDIT o ACCESS"),
    service:        Optional[str]      = Query(None, description="Microservicio que generó el evento"),
    severity:       Optional[str]      = Query(None, description="DEBUG, INFO, WARNING, ERROR o CRITICAL"),
    from_date:      Optional[datetime] = Query(None, description="Filtrar logs desde esta fecha (ISO 8601)"),
    to_date:        Optional[datetime] = Query(None, description="Filtrar logs hasta esta fecha (ISO 8601)"),
    user_id:        Optional[str]      = Query(None, description="ID del usuario o microservicio"),
    correlation_id: Optional[str]      = Query(None, description="ID de correlación para trazabilidad"),
) -> dict:
    """Consulta de MongoDB con solo los filtros que llegaron."""
    # Se busca por lo mismo que se guardó: los identificadores sensibles van enmascarados
    campos = {"type": type, "service": service, "severity": severity,
              "user_id": user_id and ocultar(user_id),
              "correlation_id": correlation_id and ocultar_referencia(correlation_id)}
    consulta: dict = {campo: valor for campo, valor in campos.items() if valor}
    rango = {op: valor for op, valor in (("$gte", from_date), ("$lte", to_date)) if valor}
    if rango:
        consulta["timestamp"] = rango
    return consulta

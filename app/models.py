# app/models.py
import json
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, Optional

from pydantic import AfterValidator, BaseModel, Field

# ---------------------------------------------------------------------------
# Política de retención por tipo — usada en POST para calcular expires_at
# Nunca se expone al cliente: la API lo gestiona internamente.
# ---------------------------------------------------------------------------
RETENTION: dict[str, timedelta] = {
    "ACCESS":      timedelta(days=30),
    "ERROR":       timedelta(days=90),
    "SECURITY":    timedelta(days=90),
    "AUTH":        timedelta(days=365),
    "TRANSACTION": timedelta(days=365 * 3),
    "AUDIT":       timedelta(days=365 * 5),
}

# Alias de tipos para reutilizar en modelos y routes
# Tipos con valor probatorio: una vez escritos no se modifican ni se borran por API.
INMUTABLES = ("AUDIT", "TRANSACTION")
# Tampoco se tocan por API los de seguridad, aunque no van encadenados.
PROTEGIDOS = (*INMUTABLES, "SECURITY")

LogType = Literal["AUTH", "TRANSACTION", "SECURITY", "ERROR", "AUDIT", "ACCESS"]
Severity = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

MAX_DETAIL_BYTES = 32 * 1024
_ENTERO_MAXIMO = 2**63 - 1  # MongoDB no guarda enteros de más de 64 bits


def _revisar(valor, nivel: int = 0) -> None:
    if nivel > 20:
        raise ValueError("detail tiene demasiados niveles")
    if isinstance(valor, int) and not -_ENTERO_MAXIMO <= valor <= _ENTERO_MAXIMO:
        raise ValueError("detail tiene un número demasiado grande")
    if isinstance(valor, dict):
        for clave, hijo in valor.items():
            if "\x00" in clave:
                raise ValueError("detail tiene un nombre de campo no válido")
            _revisar(hijo, nivel + 1)
    elif isinstance(valor, list):
        for hijo in valor:
            _revisar(hijo, nivel + 1)


def _validar_detail(detail: dict) -> dict:
    _revisar(detail)
    if len(json.dumps(detail, ensure_ascii=False).encode("utf-8", "replace")) > MAX_DETAIL_BYTES:
        raise ValueError(f"detail supera {MAX_DETAIL_BYTES // 1024} KB")
    return detail


Detail = Annotated[dict[str, Any], AfterValidator(_validar_detail)]


# ---------------------------------------------------------------------------
# LogCreate — cuerpo del POST /logs
# El cliente NO envía timestamp ni expires_at: la API los calcula.
# El campo detail es dict libre para soportar los 6 sub-esquemas sin bloquear
# al equipo mientras Persona 1 finaliza los esquemas exactos.
# ---------------------------------------------------------------------------
class LogCreate(BaseModel):
    type: LogType
    severity: Severity
    service: str = Field(max_length=100)
    correlation_id: str = Field(max_length=200)
    user_id: str = Field(max_length=200)
    detail: Detail  # objeto libre, con tope de tamaño


# ---------------------------------------------------------------------------
# LogResponse — lo que devuelve la API en GET y POST
# El ObjectId de Mongo se publica como texto en "id".
# ---------------------------------------------------------------------------
class LogBatch(BaseModel):
    logs: list[LogCreate] = Field(min_length=1, max_length=1000)


class LogResponse(BaseModel):
    id: str
    type: str
    severity: str
    timestamp: datetime
    service: str
    correlation_id: str
    user_id: str
    expires_at: datetime
    detail: dict[str, Any]


# ---------------------------------------------------------------------------
# LogUpdate — cuerpo del PUT /logs/{log_id}
# Solo severity y detail son actualizables. Los demás campos son inmutables.
# ---------------------------------------------------------------------------
class LogUpdate(BaseModel):
    severity: Optional[Severity] = None
    detail:   Optional[Detail] = None

"""
Autenticación por clave de API (cabecera X-API-Key), con tres permisos:

- write: los microservicios registran eventos.
- read:  consulta de logs, trazas y estadísticas (la usa el panel).
- admin: todo lo anterior, además de corregir y borrar logs operativos.

Las claves salen de variables de entorno. Si no hay ninguna configurada para un
permiso, el acceso se niega: la API nunca queda abierta por olvido.
"""

import os
import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_VARIABLES = {
    "write": "NEXLOG_WRITE_KEY",
    "read": "NEXLOG_READ_KEY",
    "admin": "NEXLOG_ADMIN_KEY",
}


def require(permiso: str):
    """Dependencia que exige una clave con el permiso indicado (o la de admin)."""

    def verificar(clave: str | None = Security(_header)) -> None:
        if not clave:
            raise HTTPException(status_code=401, detail="Falta la cabecera X-API-Key")

        def coincide(nombre: str) -> bool:
            esperada = os.getenv(_VARIABLES[nombre], "")
            return bool(esperada) and secrets.compare_digest(clave.encode(), esperada.encode())

        if coincide(permiso) or coincide("admin"):
            return
        if any(coincide(otro) for otro in _VARIABLES):
            raise HTTPException(status_code=403, detail=f"La clave no tiene permiso de {permiso}")
        raise HTTPException(status_code=401, detail="Clave de API inválida")

    return verificar

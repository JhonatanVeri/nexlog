"""
Autenticación por clave de API (cabecera X-API-Key), con tres permisos:

- write: los microservicios registran eventos. Cada uno puede tener su propia
         clave (NEXLOG_SERVICE_KEYS), que solo sirve para registrar en su nombre.
- read:  consulta de logs, trazas y estadísticas (la usa el panel).
- admin: todo lo anterior, además de corregir y borrar logs operativos.

Las claves salen de variables de entorno. Si no hay ninguna configurada para un
permiso, el acceso se niega: la API nunca queda abierta por olvido.
"""

import os
import secrets

from fastapi import HTTPException, Request, Security
from fastapi.security import APIKeyHeader

from app.limites import anotar, origen

_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_VARIABLES = {
    "write": "NEXLOG_WRITE_KEY",
    "read": "NEXLOG_READ_KEY",
    "admin": "NEXLOG_ADMIN_KEY",
}


def _servicio_de(clave: str) -> str | None:
    """Servicio dueño de la clave, según NEXLOG_SERVICE_KEYS="servicio:clave,otro:clave"."""
    encontrado = None
    for par in os.getenv("NEXLOG_SERVICE_KEYS", "").split(","):
        nombre, _, esperada = par.strip().partition(":")
        if esperada and secrets.compare_digest(clave.encode(), esperada.encode()):
            encontrado = nombre
    return encontrado


def autorizar_servicio(duenio: str | None, servicios) -> None:
    """Impide que la clave de un servicio registre eventos a nombre de otro."""
    if duenio and any(s != duenio for s in servicios):
        raise HTTPException(status_code=403, detail=f"Esta clave solo registra eventos de {duenio}")


def require(permiso: str):
    """
    Dependencia que exige una clave con el permiso indicado (o la de admin).
    Devuelve el nombre del servicio si la clave es de uno en particular, o None.
    """

    def verificar(request: Request, clave: str | None = Security(_header)) -> str | None:
        if not clave:
            raise HTTPException(status_code=401, detail="Falta la cabecera X-API-Key")

        def coincide(nombre: str) -> bool:
            esperada = os.getenv(_VARIABLES[nombre], "")
            return bool(esperada) and secrets.compare_digest(clave.encode(), esperada.encode())

        def aceptar(servicio):
            anotar(f"clave:{clave}:{origen(request)}", "NEXLOG_RATE_LIMIT", 30000)
            return servicio

        if coincide(permiso) or coincide("admin"):
            return aceptar(None)
        servicio = _servicio_de(clave)
        if servicio and permiso == "write":
            return aceptar(servicio)
        if servicio or any(coincide(otro) for otro in _VARIABLES):
            raise HTTPException(status_code=403, detail=f"La clave no tiene permiso de {permiso}")
        anotar(f"fallo:{origen(request)}", "NEXLOG_FAILED_AUTH_LIMIT", 20)
        raise HTTPException(status_code=401, detail="Clave de API inválida")

    return verificar

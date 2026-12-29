"""Tope del cuerpo de las peticiones y freno a claves erradas y ráfagas. En memoria: un solo proceso."""
import os
import time
from collections import deque

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

MAXIMO_CUERPO = 2 * 1024 * 1024
_VENTANA = 60.0
_marcas: dict[str, deque] = {}


def reiniciar() -> None:
    _marcas.clear()


def origen(request: Request) -> str:
    """IP del cliente. Detrás de un proxy, NEXLOG_IP_HEADER dice en qué cabecera la pone."""
    cabecera = os.getenv("NEXLOG_IP_HEADER", "")
    if cabecera and request.headers.get(cabecera):
        return request.headers[cabecera]
    return request.client.host if request.client else ""


def anotar(clave: str, variable: str, defecto: int) -> None:
    """Cuenta un uso de `clave` y responde 429 al pasar el máximo por minuto (0 lo desactiva)."""
    maximo = int(os.getenv(variable) or defecto)
    if not maximo:
        return
    ahora = time.monotonic()
    if len(_marcas) > 10_000:  # no dejar que crezca sin fin
        for vieja in [k for k, v in _marcas.items() if not v or ahora - v[-1] > _VENTANA]:
            del _marcas[vieja]
    marcas = _marcas.setdefault(clave, deque())
    while marcas and ahora - marcas[0] > _VENTANA:
        marcas.popleft()
    if len(marcas) >= maximo:
        raise HTTPException(429, "Demasiadas peticiones; espere un minuto", headers={"Retry-After": "60"})
    marcas.append(ahora)


class TopeDeCuerpo:
    """Rechaza cuerpos mayores que MAXIMO_CUERPO, traigan o no Content-Length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        partes, total, mas = [], 0, True
        while mas:
            mensaje = await receive()
            if mensaje["type"] != "http.request":
                return
            partes.append(mensaje.get("body", b""))
            total += len(partes[-1])
            mas = mensaje.get("more_body", False)
            if total > MAXIMO_CUERPO:
                respuesta = JSONResponse({"detail": "El cuerpo supera 2 MB"}, status_code=413)
                return await respuesta(scope, receive, send)
        entregado = False

        async def repetir():
            nonlocal entregado
            if entregado:
                return await receive()
            entregado = True
            return {"type": "http.request", "body": b"".join(partes), "more_body": False}

        await self.app(scope, repetir, send)

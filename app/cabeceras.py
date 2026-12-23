"""Cabeceras de seguridad de todas las respuestas."""

_COMUNES = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Strict-Transport-Security": "max-age=31536000",
}

_CSP = (
    "default-src 'self'; img-src 'self' data:; font-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)

# La documentación interactiva carga Swagger desde un CDN, así que no lleva esa política.
_SIN_CSP = ("/docs", "/redoc")


async def cabeceras_de_seguridad(request, call_next):
    respuesta = await call_next(request)
    respuesta.headers.update(_COMUNES)
    if not request.url.path.startswith(_SIN_CSP):
        respuesta.headers["Content-Security-Policy"] = _CSP
    return respuesta

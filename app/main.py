import logging
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from app.database import client, crear_indices
from app.routes.logs import router
from app.routes.stats import router as stats_router

logger = logging.getLogger("nexlog")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Ciclo de vida de la app:
    - Al iniciar: crear índices en MongoDB (idempotente, seguro correrlo siempre).
    - Al cerrar: nada que limpiar (Motor cierra la conexión automáticamente).
    """
    await crear_indices()
    yield

app = FastAPI(
    title="NexLog API",
    description=(
        "Sistema de observabilidad y logging para Nequi (Bancolombia). "
        "Registra 6 tipos de eventos: AUTH, TRANSACTION, SECURITY, ERROR, AUDIT, ACCESS."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Todos los endpoints bajo /api/v1
app.include_router(router, prefix="/api/v1")
app.include_router(stats_router, prefix="/api/v1")


@app.get("/health")
async def health(response: Response):
    """Estado del servicio. Responde 503 si la base de datos no contesta."""
    try:
        await client.admin.command("ping")
        return {"status": "ok", "service": "nexlog-api", "database": "connected"}
    except Exception:
        logger.exception("MongoDB no responde")
        response.status_code = 503
        return {"status": "error", "service": "nexlog-api", "database": "unavailable"}


# Panel web compilado (lo genera la primera etapa del Dockerfile). Va al final
# para no tapar las rutas de la API.
_PANEL = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _PANEL.is_dir():
    app.mount("/", StaticFiles(directory=_PANEL, html=True), name="panel")

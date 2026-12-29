import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles

from app.alertas import vigilar
from app.cabeceras import cabeceras_de_seguridad
from app.database import client, crear_indices, get_collection
from app.limites import TopeDeCuerpo
from app.routes.exportar import router as exportar_router
from app.routes.logs import router
from app.routes.sistema import router as sistema_router
from app.routes.stats import router as stats_router
from app.routes.vigilancia import router as vigilancia_router

logger = logging.getLogger("nexlog")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Ciclo de vida de la app:
    - Al iniciar: crear índices en MongoDB (idempotente, seguro correrlo siempre).
    - Al cerrar: nada que limpiar (Motor cierra la conexión automáticamente).
    """
    await crear_indices()
    webhook = os.getenv("NEXLOG_ALERT_WEBHOOK")
    tarea = asyncio.create_task(vigilar(get_collection(), webhook)) if webhook else None
    yield
    if tarea:
        tarea.cancel()

app = FastAPI(
    title="NexLog API",
    description=(
        "Sistema de observabilidad y logging para Nequi (Bancolombia). "
        "Registra 6 tipos de eventos: AUTH, TRANSACTION, SECURITY, ERROR, AUDIT, ACCESS."
    ),
    version="1.0.0",
    lifespan=lifespan,
    # La documentación interactiva solo se publica si se pide (NEXLOG_DOCS=1)
    docs_url="/docs" if os.getenv("NEXLOG_DOCS") == "1" else None,
    redoc_url=None,
    openapi_url="/openapi.json" if os.getenv("NEXLOG_DOCS") == "1" else None,
)

app.add_middleware(TopeDeCuerpo)
app.middleware("http")(cabeceras_de_seguridad)

# Todos los endpoints bajo /api/v1
# Exportar va antes: si no, /logs/{log_id} tomaría "exportar" como un ID.
app.include_router(exportar_router, prefix="/api/v1")
app.include_router(router, prefix="/api/v1")
app.include_router(stats_router, prefix="/api/v1")
app.include_router(vigilancia_router, prefix="/api/v1")
app.include_router(sistema_router, prefix="/api/v1")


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

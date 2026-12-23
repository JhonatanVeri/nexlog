"""Contra MongoDB real: agregaciones del panel y protección de los logs inmutables."""

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.main import app

ADMIN = {"X-API-Key": "clave-admin"}


@pytest_asyncio.fixture(loop_scope="function")
async def client(monkeypatch):
    mongo = AsyncIOMotorClient(os.getenv("MONGO_URL", "mongodb://localhost:27017"))
    coleccion = mongo["nexlog_test_api"]["logs"]
    await coleccion.drop()
    monkeypatch.setattr("app.routes.logs.get_collection", lambda: coleccion)
    monkeypatch.setattr("app.routes.stats.get_collection", lambda: coleccion)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test", headers=ADMIN) as ac:
        yield ac
    await mongo.drop_database("nexlog_test_api")
    mongo.close()


def _log(tipo, severidad="INFO", servicio="pagos-service"):
    return {"type": tipo, "severity": severidad, "service": servicio,
            "correlation_id": "corr_it", "user_id": "usr_it", "detail": {}}


@pytest.mark.integration
async def test_lote_estadisticas_e_inmutabilidad(client):
    vacio = (await client.get("/api/v1/stats")).json()
    assert vacio["total"] == 0 and vacio["por_dia"] == []

    lote = [_log("AUDIT"), _log("ERROR", "ERROR"), _log("ERROR", "CRITICAL", "auth-service")]
    assert (await client.post("/api/v1/logs/batch", json={"logs": lote})).json() == {"insertados": 3}

    stats = (await client.get("/api/v1/stats")).json()
    assert stats["total"] == 3
    assert stats["por_tipo"][0] == {"nombre": "ERROR", "total": 2}
    assert {s["nombre"] for s in stats["errores_por_servicio"]} == {"pagos-service", "auth-service"}
    assert stats["por_dia"][0]["errores"] == 2

    logs = (await client.get("/api/v1/logs", params={"limit": 10})).json()["data"]
    audit = next(l for l in logs if l["type"] == "AUDIT")
    error = next(l for l in logs if l["type"] == "ERROR")
    assert (await client.delete(f"/api/v1/logs/{audit['_id']}")).status_code == 403
    assert (await client.delete(f"/api/v1/logs/{error['_id']}")).status_code == 204
    assert (await client.get("/api/v1/logs")).json()["total"] == 2

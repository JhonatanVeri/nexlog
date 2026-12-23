from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId
from httpx import ASGITransport, AsyncClient

from app.main import app

ESCRITURA = {"X-API-Key": "clave-escritura"}
LECTURA = {"X-API-Key": "clave-lectura"}


def _anonimo():
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.parametrize("metodo, ruta", [
    ("GET", "/api/v1/logs"),
    ("POST", "/api/v1/logs"),
    ("POST", "/api/v1/logs/batch"),
    ("GET", "/api/v1/logs/traza/x"),
    ("GET", f"/api/v1/logs/{ObjectId()}"),
    ("PUT", f"/api/v1/logs/{ObjectId()}"),
    ("DELETE", f"/api/v1/logs/{ObjectId()}"),
    ("GET", "/api/v1/stats"),
])
async def test_sin_clave_o_con_clave_falsa_devuelve_401(metodo, ruta):
    async with _anonimo() as client:
        assert (await client.request(metodo, ruta)).status_code == 401
        assert (await client.request(metodo, ruta, headers={"X-API-Key": "otra"})).status_code == 401


async def test_cada_clave_solo_sirve_para_lo_suyo(log_valido):
    async with _anonimo() as client:
        assert (await client.get("/api/v1/logs", headers=ESCRITURA)).status_code == 403
        assert (await client.post("/api/v1/logs", headers=LECTURA, json=log_valido)).status_code == 403
        assert (await client.delete(f"/api/v1/logs/{ObjectId()}", headers=ESCRITURA)).status_code == 403


async def test_sin_claves_configuradas_no_entra_nadie(monkeypatch):
    for nombre in ("NEXLOG_WRITE_KEY", "NEXLOG_READ_KEY", "NEXLOG_ADMIN_KEY"):
        monkeypatch.delenv(nombre)
    async with _anonimo() as client:
        assert (await client.get("/api/v1/logs", headers={"X-API-Key": ""})).status_code == 401
        assert (await client.get("/api/v1/logs", headers=LECTURA)).status_code == 401


@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
async def test_un_log_inmutable_no_se_cambia(client, metodo):
    with patch("app.routes.logs.get_collection") as coleccion:
        col = AsyncMock()
        col.find_one_and_update.return_value = None
        col.delete_one.return_value = MagicMock(deleted_count=0)
        col.find_one.return_value = {"type": "AUDIT"}
        coleccion.return_value = col
        respuesta = await client.request(metodo, f"/api/v1/logs/{ObjectId()}", json={"severity": "INFO"})
    assert respuesta.status_code == 403


async def test_lote_inserta_todos(client, log_valido):
    with patch("app.routes.logs.get_collection") as coleccion:
        col = AsyncMock()
        col.insert_many.return_value = MagicMock(inserted_ids=[1, 2])
        coleccion.return_value = col
        respuesta = await client.post("/api/v1/logs/batch", json={"logs": [log_valido, log_valido]})
    assert respuesta.status_code == 201
    assert respuesta.json() == {"insertados": 2}


@pytest.mark.parametrize("cuantos", [0, 1001])
async def test_lote_fuera_de_limites(client, log_valido, cuantos):
    respuesta = await client.post("/api/v1/logs/batch", json={"logs": [log_valido] * cuantos})
    assert respuesta.status_code == 422

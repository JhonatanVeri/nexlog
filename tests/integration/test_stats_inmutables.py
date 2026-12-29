"""Contra MongoDB real: agregaciones del panel y protección de los logs inmutables."""

import os
from datetime import timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.alertas import avisar
from app.anclar import anclar
from app.cadena import puntas_de
from app.database import crear_indices
from app.main import app
from app.models import RETENTION

ADMIN = {"X-API-Key": "clave-admin"}
client_col: list = []


@pytest_asyncio.fixture(loop_scope="function")
async def client(monkeypatch):
    mongo = AsyncIOMotorClient(os.getenv("MONGO_URL", "mongodb://localhost:27017"), tz_aware=True)
    coleccion = mongo["nexlog_test_api"]["logs"]
    await coleccion.drop()
    monkeypatch.setattr("app.routes.logs.get_collection", lambda: coleccion)
    monkeypatch.setattr("app.routes.stats.get_collection", lambda: coleccion)
    monkeypatch.setattr("app.routes.vigilancia.get_collection", lambda: coleccion)
    monkeypatch.setattr("app.routes.exportar.get_collection", lambda: coleccion)
    monkeypatch.setattr("app.routes.sistema.get_collection", lambda: coleccion)
    monkeypatch.setattr("app.database.get_collection", lambda: coleccion)
    await crear_indices()
    client_col.append(coleccion)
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
    assert vacio["total"] == 0 and len(vacio["por_dia"]) == 30

    lote = [_log("AUDIT"), _log("ERROR", "ERROR"), _log("ERROR", "CRITICAL", "auth-service")]
    assert (await client.post("/api/v1/logs/batch", json={"logs": lote})).json() == {"insertados": 3}

    stats = (await client.get("/api/v1/stats")).json()
    assert stats["total"] == 3
    assert stats["por_tipo"][0] == {"nombre": "ERROR", "total": 2}
    assert {s["nombre"] for s in stats["errores_por_servicio"]} == {"pagos-service", "auth-service"}
    assert stats["por_dia"][-1]["errores"] == 2

    logs = (await client.get("/api/v1/logs", params={"limit": 10})).json()["data"]
    audit = next(d for d in logs if d["type"] == "AUDIT")
    error = next(d for d in logs if d["type"] == "ERROR")
    assert (await client.delete(f"/api/v1/logs/{audit['id']}")).status_code == 403
    assert (await client.delete(f"/api/v1/logs/{error['id']}")).status_code == 204
    assert (await client.get("/api/v1/logs")).json()["total"] == 3  # el borrado queda auditado


@pytest.mark.integration
async def test_cadena_detecta_alteraciones_en_la_base(client):
    coleccion = client_col[-1]
    for n in range(4):
        cuerpo = {**_log("AUDIT"), "detail": {"cambio": n, "valor": 1.5, "texto": "límite ñ"}}
        assert (await client.post("/api/v1/logs", json=cuerpo)).status_code == 201
    lote = [_log("TRANSACTION"), _log("ACCESS"), _log("TRANSACTION")]
    assert (await client.post("/api/v1/logs/batch", json={"logs": lote})).json() == {"insertados": 3}

    async def estado(tipo):
        cadenas = (await client.get("/api/v1/auditoria/verificar")).json()["cadenas"]
        return next(c for c in cadenas if c["tipo"] == tipo)

    assert (await estado("AUDIT"))["revisados"] == 4 and (await estado("AUDIT"))["integra"]
    assert (await estado("TRANSACTION"))["revisados"] == 2

    await coleccion.update_one({"type": "AUDIT", "seq": 2}, {"$set": {"detail.cambio": 99}})
    assert "alterado" in (await estado("AUDIT"))["problema"]
    await coleccion.delete_one({"type": "AUDIT", "seq": 2})
    assert "Falta" in (await estado("AUDIT"))["problema"]
    assert (await estado("TRANSACTION"))["integra"]


@pytest.mark.integration
async def test_alertas_y_aviso_una_sola_vez(client, monkeypatch):
    lote = [_log("SECURITY", "CRITICAL", "fraude-service") for _ in range(5)]
    await client.post("/api/v1/logs/batch", json={"logs": lote})
    activas = (await client.get("/api/v1/alertas")).json()["alertas"]
    assert [(a["regla"], a["sujeto"], a["total"]) for a in activas] == [("seguridad_usuario", "usr_it", 5)]

    enviados = []

    class Respuesta:
        def raise_for_status(self):
            pass

    async def post(self, url, json):
        enviados.append(json)
        return Respuesta()

    with monkeypatch.context() as m:
        m.setattr("app.alertas.httpx.AsyncClient.post", post)
        claves = await avisar(client_col[-1], "http://aviso", set(), 60)
        await avisar(client_col[-1], "http://aviso", claves, 60)
    assert len(enviados) == 1


@pytest.mark.integration
async def test_exportar_csv_y_estado_del_sistema(client):
    lote = [_log("ERROR", "ERROR"), _log("ACCESS", servicio="api-gateway")]
    await client.post("/api/v1/logs/batch", json={"logs": lote})

    csv = await client.get("/api/v1/logs/exportar", params={"type": "ERROR"})
    assert csv.headers["x-total"] == "1"
    filas = csv.text.lstrip("\ufeff").splitlines()
    assert filas[0].startswith("timestamp;type;") and len(filas) == 2 and "pagos-service" in filas[1]

    estado = (await client.get("/api/v1/sistema")).json()
    assert estado["base"]["eventos"] == 2 and estado["base"]["bytes"] > 0
    assert {s["nombre"]: s["errores_24h"] for s in estado["servicios"]} == {"pagos-service": 1, "api-gateway": 0}


async def _estado_audit(client):
    cadenas = (await client.get("/api/v1/auditoria/verificar")).json()["cadenas"]
    return next(c for c in cadenas if c["tipo"] == "AUDIT")


async def _crear_auditorias(client, cuantas):
    lote = [_log("AUDIT") for _ in range(cuantas)]
    assert (await client.post("/api/v1/logs/batch", json={"logs": lote})).status_code == 201


@pytest.mark.integration
@pytest.mark.parametrize("filtro, problema", [
    ({"seq": {"$gt": 2}}, "recientes"),
    ({"seq": {"$lte": 2}}, "antiguos"),
    ({}, "antiguos"),
])
async def test_cadena_detecta_borrado_en_los_extremos(client, filtro, problema):
    coleccion = client_col[-1]
    await _crear_auditorias(client, 4)
    assert (await _estado_audit(client))["integra"]

    await coleccion.delete_many(filtro)
    estado = await _estado_audit(client)
    assert not estado["integra"] and problema in estado["problema"]

    # Seguir escribiendo no tapa el borrado
    await _crear_auditorias(client, 1)
    assert not (await _estado_audit(client))["integra"]


@pytest.mark.integration
async def test_cadena_admite_lo_que_borra_la_retencion(client, monkeypatch):
    coleccion = client_col[-1]
    monkeypatch.setitem(RETENTION, "AUDIT", timedelta(seconds=-86400))
    await _crear_auditorias(client, 2)
    monkeypatch.setitem(RETENTION, "AUDIT", timedelta(days=30))
    await _crear_auditorias(client, 2)
    await coleccion.delete_many({"seq": {"$lte": 2}})
    assert (await _estado_audit(client))["integra"]


@pytest.mark.integration
async def test_punta_borrada_o_falsificada_y_anclaje(client):
    coleccion = client_col[-1]
    await _crear_auditorias(client, 3)
    await puntas_de(coleccion).update_one({"_id": "AUDIT"}, {"$set": {"seq": 2}})
    assert "alterado" in (await _estado_audit(client))["problema"]

    await puntas_de(coleccion).delete_many({})
    await _crear_auditorias(client, 1)          # escribir no vuelve a crear la punta
    assert "anclar" in (await _estado_audit(client))["problema"]
    assert (await anclar(coleccion))["AUDIT"] == "anclada en la posición 4"
    assert (await _estado_audit(client))["integra"]


@pytest.mark.integration
async def test_evento_falsificado_sin_sello(client):
    coleccion = client_col[-1]
    await coleccion.insert_one({"type": "AUDIT", "detail": {"anterior": True}})
    estado = await _estado_audit(client)
    assert not estado["integra"] and "sin sello" in estado["problema"]

    await anclar(coleccion)                      # al actualizar, lo que había queda registrado
    assert (await _estado_audit(client))["integra"]

    await coleccion.insert_one({"type": "AUDIT", "detail": {"falso": True}})
    await anclar(coleccion)                      # volver a anclar no lo legitima
    estado = await _estado_audit(client)
    assert not estado["integra"] and estado["sin_sello"] == 2 and "1 evento" in estado["problema"]


@pytest.mark.integration
async def test_un_cambio_de_administrador_deja_rastro_y_security_no_se_toca(client):
    for log in (_log("ERROR", "ERROR"), _log("SECURITY")):
        assert (await client.post("/api/v1/logs", json=log)).status_code == 201
    data = (await client.get("/api/v1/logs")).json()["data"]
    ids = {d["type"]: d["id"] for d in data}

    assert (await client.delete(f"/api/v1/logs/{ids['SECURITY']}")).status_code == 403
    assert (await client.delete(f"/api/v1/logs/{ids['ERROR']}")).status_code == 204
    auditoria = (await client.get("/api/v1/logs", params={"type": "AUDIT"})).json()["data"]
    assert [a["detail"]["accion"] for a in auditoria] == ["borrar"]
    assert (await client.get("/api/v1/auditoria/verificar")).json()["integra"]


@pytest.mark.integration
async def test_identificadores_sensibles_trazas_con_barra_y_fechas_con_zona(client):
    log = {**_log("AUTH"), "user_id": "3001234567", "correlation_id": "op/2026/1"}
    creado = (await client.post("/api/v1/logs", json=log)).json()
    assert creado["user_id"] == "****4567"
    assert creado["timestamp"].endswith(("Z", "+00:00"))
    assert (await client.get("/api/v1/logs", params={"user_id": "3001234567"})).json()["total"] == 1
    traza = await client.get("/api/v1/logs/traza/op%2F2026%2F1")
    assert traza.status_code == 200 and traza.json()["total_eventos"] == 1


@pytest.mark.integration
async def test_un_lote_con_un_numero_enorme_no_guarda_nada(client):
    lote = [_log("ERROR"), {**_log("AUDIT"), "detail": {"monto": 2**70}}]
    assert (await client.post("/api/v1/logs/batch", json={"logs": lote})).status_code == 422
    assert (await client.get("/api/v1/logs")).json()["total"] == 0

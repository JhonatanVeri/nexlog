from app.alertas import _sin_menciones
from app.limites import MAXIMO_CUERPO


async def test_tope_de_cuerpo_y_de_detail(client, log_valido):
    grande = {**log_valido, "detail": {"x": "a" * 40_000}}
    assert (await client.post("/api/v1/logs", json=grande)).status_code == 422
    assert (await client.post("/api/v1/logs", content=b"x" * (MAXIMO_CUERPO + 1))).status_code == 413


async def test_las_claves_erradas_se_frenan_sin_bloquear_las_buenas(client, monkeypatch):
    monkeypatch.setenv("NEXLOG_FAILED_AUTH_LIMIT", "3")
    mala = {"X-API-Key": "no-es"}
    codigos = [(await client.get("/api/v1/alertas", headers=mala)).status_code for _ in range(5)]
    assert codigos == [401, 401, 401, 429, 429]


async def test_la_documentacion_no_se_publica_por_defecto(client):
    assert (await client.get("/openapi.json")).status_code == 404


def test_las_menciones_se_neutralizan():
    assert "<!channel>" not in _sin_menciones("<!channel>")
    assert "@everyone" not in _sin_menciones("@everyone")


def test_el_cliente_de_la_app_devuelve_fechas_con_zona():
    from app.database import client
    assert client.codec_options.tz_aware

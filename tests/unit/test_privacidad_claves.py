from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.privacidad import ocultar


def test_oculta_secretos_e_identificadores():
    limpio = ocultar({
        "pin": "1234", "source_account": "3001234567", "token_issued": True, "stack_trace_hash": "abc123",
        "mensaje": "falló para ana@correo.com y 3109876543", "anidado": [{"documento_cliente": 1098765432}],
        "monto_cop": 50000, "codigo_referencia": "REF123456789",
    })
    assert limpio == {
        "pin": "***", "source_account": "****4567", "token_issued": True, "stack_trace_hash": "abc123",
        "mensaje": "falló para ****.com y ****6543", "anidado": [{"documento_cliente": "****5432"}],
        "monto_cop": 50000, "codigo_referencia": "REF123456789",
    }


@pytest.mark.parametrize("campo", [
    "api_key", "apiKey", "APIKey", "x-api-key", "Authorization", "clave", "clave_dinamica", "sessionCookie", "nip",
    "accessToken", "contraseña",
])
def test_oculta_secretos_con_cualquier_escritura(campo):
    assert ocultar({campo: "abc12345"}) == {campo: "***"}


@pytest.mark.parametrize("campo", ["accountNumber", "phoneNumber", "account-number", "numeroDocumento"])
def test_enmascara_identificadores_en_camel_case(campo):
    assert ocultar({campo: "3001234567"}) == {campo: "****4567"}


@pytest.mark.parametrize("texto, esperado", [
    ("llame al 310 987 6543", "llame al ****6543"),
    ("+57 310-987-6543", "+57 ****6543"),
    ("pagó con 4111 1111 1111 1111 hoy", "pagó con ****1111 hoy"),
    ("tarjeta 4111-1111-1111-1111", "tarjeta ****1111"),
    ("serie 1234 5678 9012 3456", "serie 1234 5678 9012 3456"),   # no pasa Luhn
    ("fecha 2026-12-27 10:30", "fecha 2026-12-27 10:30"),
])
def test_numeros_separados_en_texto_libre(texto, esperado):
    assert ocultar({"mensaje": texto}) == {"mensaje": esperado}


@pytest.mark.parametrize("ruta, cuerpo", [
    ("/api/v1/logs", lambda log: {**log, "service": "pagos-service"}),
    ("/api/v1/logs/batch", lambda log: {"logs": [log, {**log, "service": "pagos-service"}]}),
])
async def test_un_servicio_no_registra_por_otro(log_valido, ruta, cuerpo):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        respuesta = await client.post(ruta, json=cuerpo(log_valido), headers={"X-API-Key": "clave-auth"})
    assert respuesta.status_code == 403


async def test_clave_de_servicio_registra_lo_suyo_y_no_lee(log_valido):
    cabecera = {"X-API-Key": "clave-auth"}
    with patch("app.routes.logs.get_collection") as coleccion:
        col = AsyncMock()
        col.insert_many.return_value = MagicMock(inserted_ids=[1])
        coleccion.return_value = col
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            escribe = await client.post("/api/v1/logs/batch", json={"logs": [log_valido]}, headers=cabecera)
            lee = await client.get("/api/v1/logs", headers=cabecera)
    assert (escribe.status_code, lee.status_code) == (201, 403)

"""El cursor recorre todo sin repetir ni saltarse eventos, aunque compartan fecha."""

import pytest

from app import cache
from tests.integration.test_stats_inmutables import _log, client  # noqa: F401


@pytest.mark.integration
async def test_el_cursor_recorre_todo(client):  # noqa: F811
    lote = [_log("ACCESS") for _ in range(7)]  # el lote entero comparte fecha
    await client.post("/api/v1/logs/batch", json={"logs": lote})
    vistos, cursor = [], None
    while True:
        params = {"limit": 3} | ({"cursor": cursor} if cursor else {})
        pagina = (await client.get("/api/v1/logs", params=params)).json()
        vistos += [d["id"] for d in pagina["data"]]
        assert pagina["total"] == 7
        cursor = pagina["siguiente"]
        if not cursor:
            break
    assert len(vistos) == len(set(vistos)) == 7
    assert (await client.get("/api/v1/logs", params={"cursor": "nada"})).status_code == 400


@pytest.mark.integration
async def test_escribir_renueva_el_total(client):  # noqa: F811
    cache.olvidar()
    assert (await client.get("/api/v1/logs")).json()["total"] == 0
    await client.post("/api/v1/logs", json=_log("ACCESS"))
    assert (await client.get("/api/v1/logs")).json()["total"] == 1
    assert (await client.get("/api/v1/stats")).json()["total"] == 1

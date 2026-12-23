from fastapi.testclient import TestClient

from app.filtros import filtro_logs
from app.main import app
from app.routes.exportar import _celda


def test_las_respuestas_llevan_cabeceras_de_seguridad():
    cabeceras = TestClient(app).get("/no-existe").headers
    assert cabeceras["x-frame-options"] == "DENY"
    assert "default-src 'self'" in cabeceras["content-security-policy"]


def test_la_documentacion_no_lleva_politica_de_contenido():
    assert "content-security-policy" not in TestClient(app).get("/docs").headers


def test_el_csv_no_deja_pasar_formulas():
    assert _celda('=HYPERLINK("x")') == "'=HYPERLINK(\"x\")"
    assert _celda("pagos-service") == "pagos-service"


def test_el_filtro_solo_incluye_lo_que_llega():
    vacio = dict.fromkeys(["type", "service", "severity", "from_date", "to_date", "user_id", "correlation_id"])
    assert filtro_logs(**vacio) == {}
    assert filtro_logs(**{**vacio, "type": "AUDIT"}) == {"type": "AUDIT"}

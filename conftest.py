import os
import sys

import pytest

sys.path.insert(0, os.path.abspath("."))

from app import cache, limites  # noqa: E402

# Claves de prueba; se fijan antes de importar la aplicación.
os.environ["NEXLOG_WRITE_KEY"] = "clave-escritura"
os.environ["NEXLOG_READ_KEY"] = "clave-lectura"
os.environ["NEXLOG_ADMIN_KEY"] = "clave-admin"
os.environ["NEXLOG_SERVICE_KEYS"] = "auth-service:clave-auth"
os.environ["NEXLOG_CHAIN_KEY"] = "clave-cadena"


@pytest.fixture(autouse=True)
def sin_limites_acumulados():
    limites.reiniciar()
    cache.olvidar()

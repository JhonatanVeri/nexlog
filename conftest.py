import sys
import os
sys.path.insert(0, os.path.abspath("."))

# Claves de prueba; se fijan antes de importar la aplicación.
os.environ["NEXLOG_WRITE_KEY"] = "clave-escritura"
os.environ["NEXLOG_READ_KEY"] = "clave-lectura"
os.environ["NEXLOG_ADMIN_KEY"] = "clave-admin"
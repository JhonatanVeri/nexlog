# Publicar la demo

Resultado: el panel en una URL pública, con datos inventados y una clave que solo permite leer.

## 1. Base de datos (MongoDB Atlas)

1. Crea un clúster gratuito (M0).
2. Crea un usuario de base de datos con una contraseña larga y aleatoria.
3. En *Network Access* permite `0.0.0.0/0`. El plan gratuito de Render no tiene IP fija,
   así que la única barrera es esa contraseña: úsalo solo con datos de demostración.
4. Copia la cadena de conexión (`mongodb+srv://...`).

## 2. Aplicación (Render)

1. *New > Blueprint* y elige este repositorio; Render lee `render.yaml`.
2. Completa las variables que pide:
   - `MONGO_URL`: la cadena de Atlas.
   - `NEXLOG_READ_KEY`: la clave que vas a publicar, por ejemplo `demo-lectura`.
   - `NEXLOG_CHAIN_KEY`: un valor aleatorio. Guárdalo: lo necesitas para cargar los datos.

No configures `NEXLOG_WRITE_KEY` ni `NEXLOG_SERVICE_KEYS`: así nadie puede escribir con una clave
publicada. La clave de administración la genera Render; no la compartas.

## 3. Datos de ejemplo

Desde tu equipo, en la raíz del repositorio y con la misma `NEXLOG_CHAIN_KEY` de Render
(si no coincide, la verificación de auditoría dirá que los datos fueron alterados):

```bash
pip install -r requirements.txt
MONGO_URL="mongodb+srv://..." DB_NAME=nexlog_demo NEXLOG_CHAIN_KEY="..." python scripts/seed.py --reiniciar
```

`--reiniciar` **borra** la colección antes de cargarla. Repítelo cuando quieras datos recientes:
las alertas solo miran como máximo los últimos 7 días.

## 4. En el README

Agrega al principio la URL y la clave de lectura. En el plan gratuito el servicio se duerme
tras un rato sin visitas y la primera carga tarda cerca de un minuto; conviene avisarlo.

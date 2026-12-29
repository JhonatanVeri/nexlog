# NexLog — Observabilidad y trazabilidad para una fintech

Registra los eventos de cada operación financiera (planteado sobre el caso de **Nequi**), los conserva el tiempo que exige cada tipo y permite reconstruir, paso a paso, qué pasó con una transacción que atravesó varios microservicios.

`FastAPI` · `MongoDB 7` · `React + TypeScript + Vite` · `Docker` · `pytest` · `k6`

![Recorrido por el panel](docs/panel/demo.gif)

## Qué hace

- **Ingesta** de 6 tipos de evento, uno a uno o en lotes de hasta 1000.
- **Trazabilidad:** todos los eventos con el mismo `correlation_id`, en orden y en una línea de tiempo.
- **Panel web:** totales, evolución diaria, errores por servicio y explorador con filtros.
- **Retención automática** con índices TTL, según el tipo de evento.
- **Alertas:** usuarios que acumulan eventos de seguridad y servicios que acumulan errores, en el panel y opcionalmente por webhook (Slack o Discord).
- **Privacidad:** contraseñas, cuentas, celulares, documentos y correos de `detail` se ocultan antes de guardarse.
- **Auditoría verificable:** `AUDIT` y `TRANSACTION` van encadenados con HMAC; alterar o borrar uno en la base se detecta.
- **Acceso:** claves de API por permiso y por microservicio; MongoDB con usuario y contraseña, sin puerto publicado.

| Traza de una operación | Explorador |
|---|---|
| ![Traza](docs/panel/traza.png) | ![Explorador](docs/panel/explorador.png) |

**En el panel:** modo claro y oscuro, barra lateral plegable, campana que avisa las alertas nuevas, resumen que se actualiza solo, búsquedas que quedan en la URL, exportación a CSV y una pantalla de estado del sistema. Las respuestas llevan cabeceras de seguridad, incluida una política de contenido.

## Arranque

Solo necesitas Docker.

```bash
cp .env.example .env              # y cambia los valores
docker compose up -d --build
docker compose exec api python scripts/seed.py
```

Abre <http://localhost:8000> y entra con tu `NEXLOG_READ_KEY`. La documentación interactiva de la API se activa con `NEXLOG_DOCS=1` en `.env` y queda en <http://localhost:8000/docs>.

> Si ya habías levantado una versión anterior, el volumen de MongoDB se creó sin contraseña y la API no podrá autenticarse. `docker compose down -v` lo recrea, **borrando los datos que tenga**.

## API

Todas las rutas bajo `/api/v1` exigen la cabecera `X-API-Key`. La clave de administración sirve para todo.

| Método y ruta | Permiso | Descripción |
|---|---|---|
| `POST /logs` | escritura | Registra un evento |
| `POST /logs/batch` | escritura | Registra hasta 1000 eventos |
| `GET /logs` | lectura | Lista con filtros y paginación |
| `GET /logs/{id}` | lectura | Un evento |
| `GET /logs/traza/{correlation_id}` | lectura | La operación completa |
| `GET /stats?days=30` | lectura | Totales para el panel |
| `GET /logs/exportar` | lectura | CSV con los filtros del listado (hasta 10.000) |
| `GET /sistema` | lectura | Estado de la API, la base y cada microservicio |
| `GET /alertas?minutes=1440` | lectura | Alertas activas |
| `GET /auditoria/verificar` | lectura | Integridad de `AUDIT` y `TRANSACTION` |
| `PUT /logs/{id}` | administración | Corrige un evento operativo |
| `DELETE /logs/{id}` | administración | Borra un evento operativo |

**Claves por servicio:** con `NEXLOG_SERVICE_KEYS="pagos-service:...,auth-service:..."` cada microservicio solo puede registrar eventos a su nombre. La clave de escritura compartida es opcional.

**Alertas:** por defecto, 5 eventos `SECURITY` de un usuario o 20 errores de un servicio dentro de la ventana (`NEXLOG_ALERT_SECURITY`, `NEXLOG_ALERT_ERRORS`). Con `NEXLOG_ALERT_WEBHOOK` se envían solas cada vez que aparece una nueva.

**Límites de la cadena de sellos:** detecta cambios, huecos y borrados por el principio o el final (la punta de cada cadena se guarda sellada en la colección `logs_puntas`). No detecta que se borren a la vez los eventos y su punta, ni que se restaure una copia anterior de ambos; para eso hay que anotar `ultimo_sello` fuera de la base. Al actualizar una instalación con eventos ya sellados, ejecuta una vez `python -m app.anclar`, que también registra los eventos anteriores al sello; cualquier otro `AUDIT` o `TRANSACTION` sin sello hace fallar la verificación. Quien tenga `NEXLOG_CHAIN_KEY` puede rehacerla.

`GET /health` no pide clave y responde 503 si la base de datos no está disponible.

## Arquitectura

![Flujo de alto nivel](docs/diagramas/diagrama_alto_nivel.png)

Más diagramas: [componentes](docs/diagramas/diagrama_componentes.png) y [despliegue](docs/diagramas/diagrama_despliegue.png).

## Modelo entidad-relación

MongoDB: una sola colección.

```mermaid
erDiagram
    logs {
        ObjectId _id PK
        string type "AUTH, TRANSACTION, SECURITY, ERROR, AUDIT o ACCESS"
        string severity
        string service
        string correlation_id
        string user_id
        date timestamp
        date expires_at "indice TTL"
        object detail "cambia segun el tipo"
    }
```

## Tipos de log y política de retención

| Tipo          | Descripción                                                    | Retención  | Microservicio principal     |
|---------------|----------------------------------------------------------------|------------|-----------------------------|
| `AUTH`        | Autenticación — cada acceso a la app Nequi                     | 365 días   | auth-service                |
| `TRANSACTION` | Pagos, transferencias P2P, P2B, depósitos (Efecty, Baloto)     | 3 años     | pagos-service, pse-service  |
| `SECURITY`    | Alertas del motor antifraude                                   | 90 días    | antifraude-service          |
| `ERROR`       | Fallos técnicos del sistema                                    | 90 días    | Todos los microservicios    |
| `AUDIT`       | Cambios en datos sensibles — **obligatorio SFC 029/2014**      | 5 años     | auditoria-service           |
| `ACCESS`      | Registro HTTP de cada llamada a la API (gateway)               | 30 días    | gateway-service             |

La retención se implementa mediante un **TTL Index** en el campo `expires_at`, calculado automáticamente en cada `POST /logs` según el tipo:

```python
RETENTION = {
    "ACCESS":      timedelta(days=30),
    "ERROR":       timedelta(days=90),
    "SECURITY":    timedelta(days=90),
    "AUTH":        timedelta(days=365),
    "TRANSACTION": timedelta(days=365 * 3),
    "AUDIT":       timedelta(days=365 * 5),
}
```

## Rendimiento medido

En un portátil, con todo en Docker y 9.000 eventos de partida. Son pruebas cortas en una sola máquina: orientan, no garantizan producción.

| Prueba | Resultado |
|---|---|
| k6, mezcla de lecturas y escrituras, 85 usuarios virtuales, 1 min 30 s | 105 peticiones/s, p95 de 79 ms, 0,5 % de peticiones fallidas |
| Ingesta uno a uno, un cliente en serie | 85 eventos/s (71 con sello) |
| Ingesta en lotes de 500 (50.000 eventos `ACCESS`) | cerca de 14.000 eventos/s |
| Ingesta en lotes de 500 (50.000 `TRANSACTION`, con sello) | cerca de 10.000 eventos/s |

Se reproduce con `./run_load_test.sh`.

## Desarrollo y pruebas

```bash
pip install -r requirements.txt
pytest tests/unit                  # sin base de datos
pytest tests/integration           # con MongoDB sin contraseña en localhost:27017
cd frontend && npm ci && npm run dev   # panel con recarga; usa la API de localhost:8000
```

## Demo

Para publicarla gratis en Render y MongoDB Atlas, sigue [docs/DEMO.md](docs/DEMO.md).

## Equipo y mis aportes

NexLog nació como trabajo en equipo ([repositorio original](https://github.com/suleysuarez/nexlog)):

| Integrante | Rol en el proyecto original |
|---|---|
| Jherson Sanchez | Arquitectura de datos: MongoDB, modelos, datos de prueba e índices |
| Sebastian Valero | API: FastAPI, endpoints y trazabilidad |
| Suley Suarez | DevOps: Docker, GitHub Actions y k6 |
| Jhonatan Vera | QA y documentación: pruebas, diagramas y README |

**Mejoras que añadí después, en este repositorio** (Jhonatan Vera): autenticación por claves, registros inalterables, `/health` fiable, MongoDB protegido, claves por microservicio, carga por lotes, estadísticas, alertas, ocultamiento de datos sensibles, cadena de sellos de auditoría, el panel web en React y la medición de rendimiento.

## Regulación aplicable

| Norma                    | Organismo           | Obligación                                              | Implementación en NexLog            |
|--------------------------|---------------------|----------------------------------------------------------|-------------------------------------|
| **Circular SFC 029/2014**| Superfinanciera     | Retención mínima de 5 años para registros AUDIT          | `RETENTION["AUDIT"] = timedelta(days=365*5)` |
| **Ley 1581 de 2012**     | Congreso de Colombia| Anonimización de datos personales (IPs)                  | IPs con solo 3 octetos en `detail`  |
| **ISO/IEC 27001**        | ISO                 | Trazabilidad de accesos y cambios en sistemas críticos   | `correlation_id` + endpoint `/traza`|

---

*Universidad de Pamplona — Bases de Datos NoSQL 2025-2*

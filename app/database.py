import os

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

load_dotenv()

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "fintech_logs")

client: AsyncIOMotorClient = AsyncIOMotorClient(MONGO_URL, tz_aware=True)  # fechas con zona (UTC)
db: AsyncIOMotorDatabase = client[DB_NAME]


def get_collection():
    """Devuelve la colección 'logs'. Función separada para facilitar el mock en tests."""
    return db["logs"]


async def crear_indices():
    """
    Crea todos los índices necesarios al iniciar la app.
    - Índices simples para los filtros más comunes.
    - Índice TTL sobre expires_at para borrado automático por MongoDB.
    - Índice compuesto type+timestamp para el filtro más frecuente en k6.
    """
    col = get_collection()

    await col.create_index("timestamp", name="idx_timestamp")
    # El listado ordena por fecha e id: el cursor avanza por estos índices
    await col.create_index([("timestamp", -1), ("_id", -1)], name="idx_cursor")
    await col.create_index("type", name="idx_type")
    await col.create_index("service", name="idx_service")
    await col.create_index("user_id", name="idx_user_id")
    await col.create_index("correlation_id", name="idx_correlation_id")

    # TTL index: MongoDB elimina docs cuando expires_at < ahora
    await col.create_index(
        "expires_at",
        name="idx_ttl_expires_at",
        expireAfterSeconds=0,
    )

    # Índice compuesto para el filtro más usado: ?type=X ordenado por timestamp desc
    await col.create_index(
        [("type", 1), ("timestamp", -1), ("_id", -1)],
        name="idx_type_cursor",
    )

    # Los sustituyen los índices con _id
    for viejo in ("idx_type_timestamp", "idx_service_timestamp", "idx_severity_timestamp"):
        if viejo in await col.index_information():
            await col.drop_index(viejo)

    # Filtrar por servicio o severidad y ordenar por fecha
    await col.create_index([("service", 1), ("timestamp", -1), ("_id", -1)], name="idx_service_cursor")
    await col.create_index([("severity", 1), ("timestamp", -1), ("_id", -1)], name="idx_severity_cursor")

    await col.create_index(
        [("type", 1), ("seq", 1)],
        name="idx_cadena",
        unique=True,
        partialFilterExpression={"seq": {"$exists": True}},
    )

    print("✅ Índices creados correctamente")

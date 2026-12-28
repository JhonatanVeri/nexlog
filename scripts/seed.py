import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone

from faker import Faker
from pymongo import ASCENDING, DESCENDING, InsertOne, MongoClient
from pymongo.errors import BulkWriteError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.cadena import avanzar, puntas_de, sellar  # noqa: E402
from app.models import INMUTABLES  # noqa: E402

# ─── CONFIGURACIÓN (misma convención que app/database.py y docker-compose) ───
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "nexlog")
COL_NAME = os.getenv("COL_NAME", "logs")
TOTAL = 9_000
BATCH_SIZE = 500

fake = Faker()

# Alineado con app/models.py RETENTION (expires_at lo exige LogResponse)
RETENTION: dict[str, timedelta] = {
    "ACCESS": timedelta(days=30),
    "ERROR": timedelta(days=90),
    "SECURITY": timedelta(days=90),
    "AUTH": timedelta(days=365),
    "TRANSACTION": timedelta(days=365 * 3),
    "AUDIT": timedelta(days=365 * 5),
}

# ─── CATÁLOGOS DE NEGOCIO (contexto Nequi / Colombia) ─────────────────────────
SERVICIOS = [
    "auth-service", "pagos-service", "transferencias-service",
    "recarga-service", "retiros-service", "fraude-service",
    "notificaciones-service", "kyc-service", "gateway-pse",
    "gateway-ach", "api-gateway", "sesiones-service",
]

VERSIONES_APP = ["4.18.0", "4.19.1", "4.20.0", "4.21.3", "5.0.0", "5.1.2"]

CIUDADES_CO = [
    "Bogotá", "Medellín", "Cali", "Barranquilla", "Cartagena",
    "Bucaramanga", "Pereira", "Manizales", "Cúcuta", "Ibagué",
    "Santa Marta", "Villavicencio", "Pasto", "Montería", "Neiva",
]

OPERADORES_CO = ["Claro", "Movistar", "Tigo", "WOM", "ETB"]

DISPOSITIVOS = [
    "Samsung Galaxy S23", "Samsung Galaxy A54", "Xiaomi Redmi Note 12",
    "iPhone 14", "iPhone 13", "Motorola Edge 40", "Huawei P50",
    "OPPO A78", "Realme 11 Pro", "iPhone 12",
]

SISTEMAS_OS = ["Android 13", "Android 14", "iOS 16.5", "iOS 17.0", "Android 12"]

METODOS_PAGO = ["PSE", "ACH", "NEQUI_P2P", "QR_PAGO", "LINK_COBRO"]

TIPOS_TRANSACCION = [
    "TRANSFERENCIA_P2P", "RECARGA_CELULAR", "PAGO_SERVICIOS",
    "RETIRO_ATM", "PAGO_QR", "ENVIO_INTERNACIONAL",
]

ERRORES_TECNICOS = [
    "ConnectionTimeout", "MongoDBUnavailable", "PSEGatewayError",
    "ACHRejected", "TokenExpired", "RateLimitExceeded",
    "NullPointerException", "InvalidJWTSignature", "CircuitBreakerOpen",
]

ACCIONES_AUDIT = [
    "ACTUALIZAR_LIMITE_TRANSACCION", "CAMBIO_PIN", "MODIFICAR_DATOS_PERSONALES",
    "ACTIVAR_CUENTA", "DESACTIVAR_CUENTA", "CAMBIO_NUMERO_CELULAR",
    "ACTUALIZAR_DATOS_BANCARIOS", "RESTABLECER_CONTRASENA",
]

ALERTAS_SEGURIDAD = [
    "INTENTOS_LOGIN_EXCESIVOS", "IP_LISTA_NEGRA", "PATRON_FRAUDE_DETECTADO",
    "DISPOSITIVO_NO_RECONOCIDO", "GEOLOCALIZACION_SOSPECHOSA",
    "TRANSACCION_MONTO_INUSUAL", "MULTIPLE_SESION_ACTIVA",
]

METODOS_HTTP = ["GET", "POST", "PUT", "DELETE", "PATCH"]

ENDPOINTS_API = [
    "/api/v1/transferencias", "/api/v1/recargas", "/api/v1/pagos",
    "/api/v1/auth/login", "/api/v1/auth/logout", "/api/v1/usuarios/perfil",
    "/api/v1/retiros", "/api/v1/historial", "/api/v1/qr/generar",
]


def nuevo_correlation_id() -> str:
    return f"corr_nequi_{uuid.uuid4().hex[:16]}"


def timestamp_aleatorio() -> datetime:
    delta = timedelta(
        days=random.randint(0, 90),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
        seconds=random.randint(0, 59),
    )
    return datetime.now(timezone.utc) - delta


_TRAZAS: dict[str, tuple[datetime, str]] = {}


def base_log(log_type: str, severity: str, service: str, correlation_id: str) -> dict:
    # Una operación dura segundos y es de un solo usuario.
    if correlation_id not in _TRAZAS:
        _TRAZAS[correlation_id] = (timestamp_aleatorio(), f"usr_{uuid.uuid4().hex[:10]}")
    inicio, usuario = _TRAZAS[correlation_id]
    ts = inicio + timedelta(milliseconds=random.randint(0, 8_000))
    return {
        "type": log_type,
        "severity": severity,
        "timestamp": ts,
        "service": service,
        "correlation_id": correlation_id,
        "user_id": usuario,
        "version_app": random.choice(VERSIONES_APP),
        "expires_at": ts + RETENTION[log_type],
        "detail": {},
    }


def detalle_auth() -> dict:
    metodo = random.choice(["PIN", "BIOMETRIA", "OTP_SMS", "FACE_ID"])
    exitoso = random.random() > 0.15
    return {
        "metodo_autenticacion": metodo,
        "exitoso":              exitoso,
        "intentos_fallidos":    0 if exitoso else random.randint(1, 5),
        "dispositivo":          random.choice(DISPOSITIVOS),
        "sistema_operativo":    random.choice(SISTEMAS_OS),
        "ciudad":               random.choice(CIUDADES_CO),
        "operador":             random.choice(OPERADORES_CO),
        "token_generado":       exitoso,
        "sesion_id":            f"ses_{uuid.uuid4().hex[:12]}" if exitoso else None,
        "razon_fallo":          None if exitoso else random.choice([
            "PIN_INCORRECTO", "BIOMETRIA_NO_COINCIDE", "OTP_EXPIRADO"
        ]),
    }


def detalle_transaction() -> dict:
    tipo_tx = random.choice(TIPOS_TRANSACCION)
    monto   = round(random.uniform(1_000, 5_000_000), 0)
    exitosa = random.random() > 0.08
    return {
        "tipo_transaccion":   tipo_tx,
        "monto_cop":          monto,
        "metodo_pago":        random.choice(METODOS_PAGO),
        "ciudad_origen":      random.choice(CIUDADES_CO),
        "ciudad_destino":     random.choice(CIUDADES_CO),
        "exitosa":            exitosa,
        "codigo_referencia":  f"REF{random.randint(100000000, 999999999)}",
        "tiempo_procesamiento_ms": random.randint(80, 4500),
        "canal":              random.choice(["APP_MOVIL", "USSD", "WEB"]),
        "razon_fallo":        None if exitosa else random.choice([
            "SALDO_INSUFICIENTE", "CUENTA_DESTINO_INVALIDA",
            "LIMITE_DIARIO_EXCEDIDO", "PSE_NO_DISPONIBLE",
        ]),
    }


def detalle_security() -> dict:
    nivel_riesgo = random.choice(["BAJO", "MEDIO", "ALTO", "CRITICO"])
    return {
        "tipo_alerta":        random.choice(ALERTAS_SEGURIDAD),
        "nivel_riesgo":       nivel_riesgo,
        "accion_tomada":      random.choice([
            "BLOQUEO_TEMPORAL", "NOTIFICACION_USUARIO",
            "REQUIERE_VERIFICACION", "BLOQUEO_PERMANENTE", "MONITOREO_ACTIVO",
        ]),
        "ciudad":             random.choice(CIUDADES_CO),
        "dispositivo":        random.choice(DISPOSITIVOS),
        "bloqueo_aplicado":   nivel_riesgo in ["ALTO", "CRITICO"],
        "revisado_por":       f"analista_{random.randint(1, 20):03d}" if nivel_riesgo == "CRITICO" else None,
    }


def detalle_error() -> dict:
    return {
        "tipo_error":         random.choice(ERRORES_TECNICOS),
        "mensaje":            fake.sentence(nb_words=8),
        "stack_trace_hash":   uuid.uuid4().hex[:32],
        "endpoint_afectado":  random.choice(ENDPOINTS_API),
        "tiempo_respuesta_ms": random.randint(3000, 30000),
        "reintentos":         random.randint(0, 3),
        "resuelto":           random.random() > 0.4,
        "codigo_http":        random.choice([500, 502, 503, 504, 429]),
    }


def detalle_audit() -> dict:
    return {
        "accion":             random.choice(ACCIONES_AUDIT),
        "dato_modificado":    random.choice([
            "limite_transaccion_diario", "numero_celular_hash",
            "datos_personales", "estado_cuenta", "pin_hash",
        ]),
        "valor_anterior_hash": uuid.uuid4().hex[:32],
        "valor_nuevo_hash":    uuid.uuid4().hex[:32],
        "motivo":             fake.sentence(nb_words=6),
        "ip_origen_hash":     uuid.uuid4().hex[:16],
        "aprobado_por":       f"supervisor_{random.randint(1, 10):02d}",
        "canal_solicitud":    random.choice(["APP_MOVIL", "CALL_CENTER", "OFICINA"]),
        "cumple_sfc_029":     True,
    }


def detalle_access() -> dict:
    codigo = random.choices(
        [200, 201, 400, 401, 403, 404, 429, 500, 503],
        weights=[50, 10, 10, 8, 5, 7, 3, 5, 2],
        k=1
    )[0]
    return {
        "metodo_http":        random.choice(METODOS_HTTP),
        "endpoint":           random.choice(ENDPOINTS_API),
        "codigo_respuesta":   codigo,
        "tiempo_respuesta_ms": random.randint(20, 2500),
        "bytes_respuesta":    random.randint(128, 65536),
        "user_agent":         f"NequiApp/{random.choice(VERSIONES_APP)} ({random.choice(SISTEMAS_OS)})",
        "ip_hash":            uuid.uuid4().hex[:16],
        "exitoso":            codigo < 400,
    }


TIPO_CONFIG = {
    "AUTH": {
        "cantidad":   1_800,
        "severidades": ["INFO"] * 70 + ["WARNING"] * 20 + ["ERROR"] * 10,
        "servicios":  ["auth-service", "sesiones-service", "kyc-service"],
        "detalle_fn": detalle_auth,
    },
    "TRANSACTION": {
        "cantidad":   2_250,
        "severidades": ["INFO"] * 60 + ["WARNING"] * 25 + ["ERROR"] * 15,
        "servicios":  ["pagos-service", "transferencias-service", "gateway-pse", "gateway-ach"],
        "detalle_fn": detalle_transaction,
    },
    "SECURITY": {
        "cantidad":   540,
        "severidades": ["WARNING"] * 40 + ["ERROR"] * 35 + ["CRITICAL"] * 25,
        "servicios":  ["fraude-service", "auth-service", "api-gateway"],
        "detalle_fn": detalle_security,
    },
    "ERROR": {
        "cantidad":   900,
        "severidades": ["ERROR"] * 60 + ["CRITICAL"] * 25 + ["WARNING"] * 15,
        "servicios":  SERVICIOS,
        "detalle_fn": detalle_error,
    },
    "AUDIT": {
        "cantidad":   360,
        "severidades": ["INFO"] * 50 + ["WARNING"] * 30 + ["ERROR"] * 20,
        "servicios":  ["kyc-service", "auth-service", "sesiones-service"],
        "detalle_fn": detalle_audit,
    },
    "ACCESS": {
        "cantidad":   3_150,
        "severidades": ["DEBUG"] * 20 + ["INFO"] * 65 + ["WARNING"] * 10 + ["ERROR"] * 5,
        "servicios":  ["api-gateway"] + SERVICIOS,
        "detalle_fn": detalle_access,
    },
}

# Identificadores fijos que usan k6/k6_script.js y scripts/traza.py como ejemplo.
TRAZAS_DE_EJEMPLO = [
    "corr_nequi_019e4d58e8184630", "corr_nequi_cbe175b0c3fd4fb7", "corr_nequi_4464e28d6f674d69",
    "corr_nequi_677c2faffdf44594", "corr_nequi_8d26bc3b1ede4851",
]
POOL_CORRELATION = TRAZAS_DE_EJEMPLO + [nuevo_correlation_id() for _ in range(1_500)]


def obtener_correlation_id() -> str:
    if random.random() < 0.70:
        return random.choice(POOL_CORRELATION)
    return nuevo_correlation_id()


def generar_documentos() -> list:
    docs = []
    for tipo, cfg in TIPO_CONFIG.items():
        for _ in range(cfg["cantidad"]):
            severidad = random.choice(cfg["severidades"])
            servicio  = random.choice(cfg["servicios"])
            corr_id   = obtener_correlation_id()
            # los primeros eventos garantizan que cada traza de ejemplo exista
            if len(docs) % 1_800 < len(TRAZAS_DE_EJEMPLO):
                corr_id = TRAZAS_DE_EJEMPLO[len(docs) % 1_800]
            doc = base_log(tipo, severidad, servicio, corr_id)
            doc["detail"] = cfg["detalle_fn"]()
            docs.append(doc)
    docs += incidentes_recientes()
    random.shuffle(docs)
    return docs


def incidentes_recientes() -> list:
    """Un usuario bajo ataque y un servicio fallando en la última hora, para que haya alertas."""
    docs = []
    for cantidad, tipo, severidad, servicio, detalle in [
        (8, "SECURITY", "CRITICAL", "fraude-service", detalle_security),
        (30, "ERROR", "ERROR", "gateway-pse", detalle_error),
    ]:
        usuario = "usr_demo_atacado" if tipo == "SECURITY" else "usr_demo_pse"
        for _ in range(cantidad):
            doc = base_log(tipo, severidad, servicio, nuevo_correlation_id())
            doc["timestamp"] = datetime.now(timezone.utc) - timedelta(minutes=random.randint(1, 55))
            doc.update(user_id=usuario, expires_at=doc["timestamp"] + RETENTION[tipo], detail=detalle())
            docs.append(doc)
    return docs


def sellar_inmutables(coleccion, documentos: list) -> list:
    """Encadena los AUDIT y TRANSACTION en orden cronológico."""
    ultimos = {t: coleccion.find_one({"type": t, "seq": {"$exists": True}}, sort=[("seq", -1)]) for t in INMUTABLES}
    for tipo in INMUTABLES:
        punta = puntas_de(coleccion).find_one({"_id": tipo})
        if punta and punta["seq"] > (ultimos[tipo] or {}).get("seq", 0):
            ultimos[tipo] = punta
    listos = []
    for doc in sorted(documentos, key=lambda d: d["timestamp"]):
        doc["timestamp"] = doc["timestamp"].replace(microsecond=doc["timestamp"].microsecond // 1000 * 1000)
        doc["expires_at"] = doc["timestamp"] + RETENTION[doc["type"]]
        if doc["type"] in INMUTABLES:
            doc = ultimos[doc["type"]] = sellar(doc, ultimos[doc["type"]])
        listos.append(doc)
    return listos


def insertar_en_lotes(coleccion, documentos: list):
    total_insertados = 0
    for i in range(0, len(documentos), BATCH_SIZE):
        lote = documentos[i : i + BATCH_SIZE]
        operaciones = [InsertOne(doc) for doc in lote]
        try:
            resultado = coleccion.bulk_write(operaciones, ordered=False)
            total_insertados += resultado.inserted_count
            print(f"  Lote {i // BATCH_SIZE + 1:>3} — {total_insertados:>6} / {len(documentos)} insertados")
        except BulkWriteError as bwe:
            print(f"  ⚠ Error en lote {i // BATCH_SIZE + 1}: {bwe.details['nInserted']} insertados parcialmente")
    return total_insertados


def crear_indices(coleccion):
    """Índices alineados con app/database.py."""
    print("\n📑 Creando índices...")
    coleccion.create_index([("timestamp", ASCENDING)], name="idx_timestamp")
    coleccion.create_index([("type", ASCENDING)], name="idx_type")
    coleccion.create_index([("service", ASCENDING)], name="idx_service")
    coleccion.create_index([("user_id", ASCENDING)], name="idx_user_id")
    coleccion.create_index([("correlation_id", ASCENDING)], name="idx_correlation_id")
    coleccion.create_index(
        "expires_at",
        name="idx_ttl_expires_at",
        expireAfterSeconds=0,
    )
    coleccion.create_index(
        [("type", ASCENDING), ("timestamp", DESCENDING)],
        name="idx_type_timestamp",
    )
    print("   ✓ Índices creados (timestamp, type, service, user_id, correlation_id, TTL, compuesto)")


def main():
    print("═" * 60)
    print(f"  NexLog — Seeding {TOTAL} documentos en {DB_NAME}.{COL_NAME}")
    print("═" * 60)

    client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
        print(f"✓ Conectado a MongoDB: {MONGO_URL}\n")
    except Exception as e:
        print(f"✗ No se pudo conectar a MongoDB: {e}")
        print("  Verifica MONGO_URL y que el servidor esté en marcha.")
        return

    db  = client[DB_NAME]
    col = db[COL_NAME]

    if "--reiniciar" in sys.argv:
        col.drop()
        puntas_de(col).drop()
        print("  Colección vaciada (--reiniciar).")

    existentes = col.count_documents({})
    if existentes > 0:
        respuesta = input(f"  La colección ya tiene {existentes} documentos. ¿Agregar más? [s/N]: ")
        if respuesta.strip().lower() != "s":
            print("  Operación cancelada.")
            return

    print(f"⚙  Generando {TOTAL} documentos...")
    documentos = generar_documentos()
    print(f"   ✓ {len(documentos)} documentos generados en memoria\n")

    print(f"💾 Insertando en lotes de {BATCH_SIZE}:")
    # Las cadenas sin punta se dejan así: se anclan a propósito con python -m app.anclar
    nuevas = [t for t in INMUTABLES if not col.find_one({"type": t, "seq": {"$exists": True}})]
    total = insertar_en_lotes(col, sellar_inmutables(col, documentos))
    for tipo in INMUTABLES:
        punta = puntas_de(col).find_one({"_id": tipo})
        if punta or tipo in nuevas:
            desde = punta["seq"] if punta else 0
            docs = list(col.find({"type": tipo, "seq": {"$gt": desde}}).sort("seq", 1))
            if docs:
                puntas_de(col).replace_one({"_id": tipo}, avanzar(punta, tipo, docs), upsert=True)

    crear_indices(col)
    col.create_index([("type", ASCENDING), ("seq", ASCENDING)], name="idx_cadena", unique=True,
                     partialFilterExpression={"seq": {"$exists": True}})

    print("\n📊 Resumen por tipo de log:")
    for tipo in TIPO_CONFIG:
        conteo = col.count_documents({"type": tipo})
        print(f"   {tipo:<15} {conteo:>5} documentos")

    print(f"\n✅ Seeding completado: {total} documentos insertados en '{DB_NAME}.{COL_NAME}'")
    print("═" * 60)
    client.close()


if __name__ == "__main__":
    main()

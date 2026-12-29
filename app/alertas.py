"""
Detección de dos situaciones: un usuario que acumula eventos de seguridad y un
servicio que acumula errores. Se consulta bajo demanda (GET /alertas) y, si se
configura NEXLOG_ALERT_WEBHOOK, se avisa sola una vez por cada alerta nueva.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

import httpx

logger = logging.getLogger("nexlog")


def _umbral(nombre: str, defecto: int) -> int:
    return int(os.getenv(nombre) or defecto)


async def evaluar(col, minutos: int) -> list[dict]:
    """Alertas activas en los últimos `minutos`."""
    desde = datetime.now(timezone.utc) - timedelta(minutes=minutos)
    reglas = [
        ("seguridad_usuario", {"type": "SECURITY"}, "user_id", _umbral("NEXLOG_ALERT_SECURITY", 5)),
        ("errores_servicio", {"severity": {"$in": ["ERROR", "CRITICAL"]}}, "service",
         _umbral("NEXLOG_ALERT_ERRORS", 20)),
    ]
    alertas = []
    for regla, filtro, campo, umbral in reglas:
        pipeline = [
            {"$match": {"timestamp": {"$gte": desde}, **filtro}},
            {"$group": {"_id": f"${campo}", "total": {"$sum": 1}, "ultimo": {"$max": "$timestamp"}}},
            {"$match": {"total": {"$gte": umbral}}},
            {"$sort": {"total": -1}},
            {"$limit": 50},
        ]
        for fila in await col.aggregate(pipeline).to_list(length=50):
            alertas.append({"regla": regla, "sujeto": fila["_id"], "total": fila["total"],
                            "umbral": umbral, "ultimo": fila["ultimo"].isoformat()})
    return alertas


def _sin_menciones(texto) -> str:
    """Un nombre que venga de un log no debe notificar a un canal de Slack o Discord."""
    texto = str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return texto.replace("@", "@\u200b")


async def avisar(col, url: str, enviadas: set, minutos: int) -> set:
    """Envía las alertas que no estaban activas en la pasada anterior."""
    activas = await evaluar(col, minutos)
    claves = {(a["regla"], a["sujeto"]) for a in activas}
    nuevas = [a for a in activas if (a["regla"], a["sujeto"]) not in enviadas]
    if nuevas:
        texto = "\n".join(f"NexLog: {a['regla']} {_sin_menciones(a['sujeto'])} ({a['total']} eventos)" for a in nuevas)
        async with httpx.AsyncClient(timeout=10) as http:
            # "text" lo entiende Slack y "content" Discord.
            (await http.post(url, json={"text": texto, "content": texto[:2000], "alertas": nuevas,
                                            "allowed_mentions": {"parse": []}})).raise_for_status()
    return claves


async def vigilar(col, url: str):
    """Revisa las alertas cada minuto mientras la API esté en marcha."""
    enviadas: set = set()
    while True:
        try:
            enviadas = await avisar(col, url, enviadas, _umbral("NEXLOG_ALERT_MINUTES", 60))
        except Exception:
            logger.exception("No se pudieron revisar o enviar las alertas")
        await asyncio.sleep(60)

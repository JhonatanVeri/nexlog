"""Caché breve para los conteos y agregados, que en colecciones grandes son lo más caro."""

import time

SEGUNDOS = 30
_guardado: dict[str, tuple[float, object]] = {}


async def recordar(clave: str, calcular):
    """El valor guardado si tiene menos de 30 s; si no, lo calcula y lo guarda."""
    ahora = time.monotonic()
    if (previo := _guardado.get(clave)) and ahora - previo[0] < SEGUNDOS:
        return previo[1]
    valor = await calcular()
    if len(_guardado) >= 256:  # cada filtro distinto es una clave: no crecer sin fin
        _guardado.clear()
    _guardado[clave] = (ahora, valor)
    return valor


def olvidar() -> None:
    """Tras escribir. Otros procesos se ponen al día solos cuando vence el plazo."""
    _guardado.clear()

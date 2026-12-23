"""
Oculta datos sensibles de `detail` antes de guardarlos: lo que no llega a la base
no se puede filtrar. Se decide por el nombre del campo y, para textos libres, por
patrones de correo, celular colombiano y tarjeta.
"""

import re

# Secretos: no se conserva nada.
_SECRETOS = {"password", "contrasena", "pin", "token", "otp", "secret", "cvv"}
# Identificadores: se conservan los últimos 4 caracteres para poder dar soporte.
_IDENTIFICADORES = {"cuenta", "account", "celular", "telefono", "phone", "documento",
                    "cedula", "tarjeta", "card", "email", "correo", "ip"}

_PATRONES = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),  # correo
    re.compile(r"(?<![\w])3\d{9}(?![\w])"),  # celular colombiano
    re.compile(r"(?<![\w])\d{13,19}(?![\w])"),  # tarjeta
]


def _enmascarar(valor: str) -> str:
    return f"****{valor[-4:]}" if len(valor) > 4 else "****"


def ocultar(valor, campo: str = ""):
    """Devuelve una copia de `valor` sin datos sensibles."""
    if isinstance(valor, dict):
        return {k: ocultar(v, k) for k, v in valor.items()}
    if isinstance(valor, list):
        return [ocultar(v, campo) for v in valor]
    if valor is None or isinstance(valor, bool):
        return valor
    partes = set(campo.lower().split("_"))
    if "hash" not in partes:
        if partes & _SECRETOS:
            return "***"
        if partes & _IDENTIFICADORES:
            return _enmascarar(str(valor))
    if isinstance(valor, str):
        for patron in _PATRONES:
            valor = patron.sub(lambda m: _enmascarar(m.group()), valor)
    return valor

"""
Oculta datos sensibles de `detail` antes de guardarlos: lo que no llega a la base
no se puede filtrar. Se decide por el nombre del campo y, para textos libres, por
patrones de correo, celular colombiano y tarjeta.
"""

import re

# Secretos: no se conserva nada.
_SECRETOS = {"password", "passwd", "pwd", "contrasena", "contraseña", "clave", "pin", "nip", "token", "otp",
             "secret", "cvv", "key", "apikey", "authorization", "cookie"}
# Identificadores: se conservan los últimos 4 caracteres para poder dar soporte.
_IDENTIFICADORES = {"cuenta", "account", "celular", "telefono", "phone", "documento",
                    "cedula", "tarjeta", "card", "email", "correo", "ip"}

_PATRONES = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),  # correo
    re.compile(r"(?<![\w])\d{13,19}(?![\w])"),  # tarjeta
]
# Con espacios o guiones hay más falsos positivos: la tarjeta además debe pasar Luhn.
_TARJETA_SEPARADA = re.compile(r"(?<![\w])\d(?:[ -]?\d){12,18}(?![\w])")
_CELULAR = re.compile(r"(?<![\w])3\d{2}[ -]?\d{3}[ -]?\d{4}(?![\w])")


def _enmascarar(valor: str) -> str:
    return f"****{valor[-4:]}" if len(valor) > 4 else "****"


def _luhn(digitos: str) -> bool:
    total = 0
    for i, d in enumerate(reversed(digitos)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def _solo_digitos(texto: str) -> str:
    return re.sub(r"[ -]", "", texto)


def _palabras(campo: str) -> set:
    """accountNumber, account-number y account_number dan las mismas palabras."""
    separado = re.sub(r"([a-z0-9])([A-Z])|([A-Z]+)([A-Z][a-z])", r"\1\3_\2\4", campo)
    return set(re.split(r"[\W_]+", separado.lower()))


def ocultar(valor, campo: str = ""):
    """Devuelve una copia de `valor` sin datos sensibles."""
    if isinstance(valor, dict):
        return {k: ocultar(v, k) for k, v in valor.items()}
    if isinstance(valor, list):
        return [ocultar(v, campo) for v in valor]
    if valor is None or isinstance(valor, bool):
        return valor
    partes = _palabras(campo)
    if "hash" not in partes:
        if partes & _SECRETOS:
            return "***"
        if partes & _IDENTIFICADORES:
            return _enmascarar(str(valor))
    if isinstance(valor, str):
        for patron in _PATRONES:
            valor = patron.sub(lambda m: _enmascarar(m.group()), valor)
        valor = _TARJETA_SEPARADA.sub(
            lambda m: _enmascarar(_solo_digitos(m.group())) if _luhn(_solo_digitos(m.group())) else m.group(), valor)
        valor = _CELULAR.sub(lambda m: _enmascarar(_solo_digitos(m.group())), valor)
    return valor


def ocultar_referencia(valor: str) -> str:
    """Para correlation_id: solo correo y celular; una corrida larga de dígitos suele ser un identificador."""
    valor = _PATRONES[0].sub(lambda m: _enmascarar(m.group()), valor)
    return _CELULAR.sub(lambda m: _enmascarar(_solo_digitos(m.group())), valor)

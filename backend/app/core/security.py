"""Seguridad del panel: contraseña y sesión, sin dependencias externas.

Dos piezas:

1. HASH DE CONTRASEÑA — no se guarda la contraseña, se guarda su huella.
   PBKDF2-SHA256 con sal aleatoria: la misma contraseña produce huellas
   distintas en cada proyecto, y adivinarla cuesta caro.

2. TOKEN DE SESIÓN — una cadena firmada con un secreto del servidor.
   Si alguien la modifica (por ejemplo, para alargar la fecha), la firma
   deja de coincidir y el token se rechaza. No hace falta guardar sesiones
   en la base para esto.

Uso para generar el hash:

    python -m app.core.security "mi-contraseña"
"""

import hashlib
import hmac
import os
import sys
import time

PBKDF2_ITERATIONS = 260_000
ALGORITHM = "pbkdf2_sha256"


def hash_password(password: str, *, salt: bytes | None = None, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Devuelve 'pbkdf2_sha256$iteraciones$sal$huella'."""
    salt = salt or os.urandom(16)
    huella = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{ALGORITHM}${iterations}${salt.hex()}${huella.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Compara en tiempo constante: evita filtrar información por el tiempo."""
    try:
        algoritmo, iteraciones, sal_hex, huella_hex = stored.split("$")
        if algoritmo != ALGORITHM:
            return False
        calculada = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(sal_hex), int(iteraciones)
        )
        return hmac.compare_digest(calculada.hex(), huella_hex)
    except (ValueError, TypeError):
        return False


def _firmar(payload: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def create_session_token(secret: str, ttl_seconds: int) -> str:
    """Token con fecha de caducidad y firma. Formato: v1.<expira>.<firma>."""
    expira = int(time.time()) + ttl_seconds
    payload = f"v1.{expira}"
    return f"{payload}.{_firmar(payload, secret)}"


def verify_session_token(token: str, secret: str) -> bool:
    try:
        version, expira, firma = token.split(".")
        if version != "v1":
            return False
        if int(expira) < int(time.time()):
            return False
        esperada = _firmar(f"{version}.{expira}", secret)
        return hmac.compare_digest(esperada, firma)
    except (ValueError, TypeError):
        return False


if __name__ == "__main__":  # pragma: no cover - utilidad de línea de comandos
    if len(sys.argv) != 2:
        print('Uso: python -m app.core.security "mi-contraseña"')
        raise SystemExit(1)
    print(hash_password(sys.argv[1]))

"""Normalización de teléfonos.

José va a escribir números de muchas formas:

    0994065200
    +593 98 406 5200
    593984065200
    098-406-5200

Todos son el mismo cliente. Si los guardamos como llegan, el mismo interesado
aparece tres veces y el agente le escribe tres veces. Se guarda siempre en
formato internacional: +593984065200.
"""

import re

# Ecuador: código de país 593, celulares de 9 dígitos que empiezan por 9.
PAIS_POR_DEFECTO = "593"


def normalizar_telefono(valor: str | None) -> str | None:
    """Devuelve el número en formato +593XXXXXXXXX, o None si no se puede.

    No inventa: si el número no encaja en un patrón conocido, devuelve None
    para que quien llame decida (pedir de nuevo, guardarlo crudo, avisar).
    """
    if not valor:
        return None

    limpio = re.sub(r"[\s\-().]", "", str(valor))

    if limpio.startswith("+"):
        digitos = limpio[1:]
    elif limpio.startswith("00"):
        digitos = limpio[2:]
    else:
        digitos = limpio

    if not digitos.isdigit():
        return None

    # Ya viene con código de país
    if digitos.startswith(PAIS_POR_DEFECTO) and len(digitos) == 12:
        return f"+{digitos}"

    # Formato local con cero: 09XXXXXXXX
    if len(digitos) == 10 and digitos.startswith("0"):
        return f"+{PAIS_POR_DEFECTO}{digitos[1:]}"

    # Celular sin cero ni código: 9XXXXXXXX
    if len(digitos) == 9 and digitos.startswith("9"):
        return f"+{PAIS_POR_DEFECTO}{digitos}"

    # Otro país: se respeta tal cual, con el +
    if 10 <= len(digitos) <= 15:
        return f"+{digitos}"

    return None

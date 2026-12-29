"""Órdenes del dueño por WhatsApp.

José escribe cosas como:

    "agenda a 0994065200"
    "nuevo lead 593984065200, se llama María"
    "+593 98 406 5200 pidió información"

Esto interpreta el texto y devuelve una acción. No habla con la base:
eso lo hace quien llama. Así se puede probar sin WhatsApp ni Supabase.
"""

import re

from app.core.phones import normalizar_telefono

# Un número "en bruto": dígitos con separadores opcionales y un + delante.
PATRON_NUMERO = re.compile(r"\+?\d[\d\s\-().]{6,}\d")

# "prueba", "ahora" o "urgente" saltan el horario de silencio.
PATRON_FORZAR = re.compile(r"\b(ahora|prueba|probar|urgente)\b", re.IGNORECASE)

PEDIR_NUMERO = (
    "No encontré un número en su mensaje. Escriba el teléfono del interesado "
    "y lo guardo, por ejemplo: 0984065200"
)


def extraer_telefono(texto: str) -> str | None:
    """Primer número válido del texto, normalizado. None si no hay."""
    for candidato in PATRON_NUMERO.findall(texto):
        normalizado = normalizar_telefono(candidato)
        if normalizado:
            return normalizado
    return None


def extraer_nombre(texto: str) -> str | None:
    """Busca un nombre después de 'se llama' o 'nombre:'."""
    coincidencia = re.search(
        r"(?:se\s+llama\s+|nombre[:\s]+)([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)*)",
        texto,
        re.IGNORECASE,
    )
    return coincidencia.group(1).strip() if coincidencia else None


AFIRMA = re.compile(r"^\s*(si|sí|ok|dale|confirmo|confirmado|va)\b", re.IGNORECASE)
# "SÍ 02/12 10:00" o "SÍ 2/12 10.00": día/mes y hora opcional.
PATRON_FECHA = re.compile(r"(\d{1,2})/(\d{1,2})(?:\s*(?:a\s+las\s*)?(\d{1,2})[:.](\d{2}))?")
NIEGA = re.compile(r"^\s*(no|nel|nop|rechazo|cancela)\b", re.IGNORECASE)


def interpretar(texto: str) -> dict:
    """Devuelve {"accion": ..., ...} según lo que escribió José."""
    telefono = extraer_telefono(texto)

    # Sin número: puede ser una respuesta a una aprobación pendiente.
    if not telefono:
        if AFIRMA.match(texto):
            fecha = PATRON_FECHA.search(texto)
            return {
                "accion": "confirmar_visita",
                "dia": int(fecha.group(1)) if fecha else None,
                "mes": int(fecha.group(2)) if fecha else None,
                "hora": int(fecha.group(3)) if fecha and fecha.group(3) else None,
                "minuto": int(fecha.group(4)) if fecha and fecha.group(4) else None,
            }
        if NIEGA.match(texto):
            return {"accion": "rechazar_visita"}

    if not telefono:
        return {"accion": "pedir_numero", "respuesta": PEDIR_NUMERO}

    return {
        "accion": "guardar_lead",
        "telefono": telefono,
        "nombre": extraer_nombre(texto),
        "forzar": bool(PATRON_FORZAR.search(texto)),
    }

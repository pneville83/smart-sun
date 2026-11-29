"""Buzón de salida: la cola de mensajes que el puente recoge.

Por qué una cola y no una llamada directa: el TV Box puede estar reiniciando,
sin red o apagado. Si el backend intentara enviar en el momento, el mensaje se
perdería. En la cola, espera.
"""

import logging
from datetime import datetime, timezone

from supabase import Client

logger = logging.getLogger(__name__)

LIMITE_DIARIO_POR_DEFECTO = 20


def encolar(
    db: Client,
    telefono: str,
    cuerpo: str,
    lead_id: str | None = None,
    forzar: bool = False,
) -> str | None:
    try:
        creado = (
            db.table("outbox")
            .insert(
                {
                    "phone": telefono,
                    "body": cuerpo,
                    "lead_id": lead_id,
                    "status": "pendiente",
                    "forzar": forzar,
                }
            )
            .execute()
        )
        return creado.data[0]["id"]
    except Exception as error:  # noqa: BLE001
        logger.exception("No se pudo encolar el mensaje")
        logger.debug("Detalle: %s", error)
        return None


def enviados_hoy(db: Client) -> int:
    inicio = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    respuesta = (
        db.table("outbox")
        .select("id")
        .eq("status", "enviado")
        .gte("created_at", inicio.isoformat())
        .execute()
    )
    return len(respuesta.data or [])


def puede_enviar_mas(db: Client, limite: int = LIMITE_DIARIO_POR_DEFECTO) -> bool:
    """Freno de mano: un dominio nuevo no puede arrancar con volumen."""
    return enviados_hoy(db) < limite

"""Webhooks: la puerta por donde entra el mundo exterior.

El puente de WhatsApp corre en el TV Box y llama aquí. Para que nadie más
pueda hacerlo, cada petición debe traer el secreto compartido.

El puente NO recibe llamadas: siempre inicia él. Así no hay puertos abiertos
en la casa de José.
"""

import hmac
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from supabase import Client

from app.config import settings
from app.core.phones import normalizar_telefono
from app.db import get_db
from app.services.agent import mensaje_inicial, responder
from app.services.conversations import guardar_mensaje, historial, obtener_o_crear_lead
from app.services.outbox import encolar, puede_enviar_mas
from app.services.owner_commands import interpretar

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


class MensajeEntrante(BaseModel):
    """Lo que el puente envía cuando llega un mensaje.

    Cada campo declara su alias porque el puente habla "inglés de WhatsApp"
    y aquí usamos español. `populate_by_name` permite usar ambos nombres.
    """

    telefono: str = Field(alias="from", description="Número en formato internacional")
    texto: str = Field(default="", alias="text")
    nombre: str | None = Field(default=None, alias="name")
    mensaje_id: str | None = Field(default=None, alias="message_id")

    model_config = {"populate_by_name": True}


@router.post("/whatsapp")
def whatsapp(
    mensaje: MensajeEntrante,
    x_webhook_secret: str = Header(default=""),
    db: Client | None = Depends(get_db),
) -> dict:
    # Sin secreto configurado no se atiende a nadie: fallar cerrado.
    if not settings.webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="WEBHOOK_SECRET no configurado",
        )

    # compare_digest evita filtrar el secreto por diferencias de tiempo.
    if not hmac.compare_digest(x_webhook_secret, settings.webhook_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firma inválida",
        )

    # Un solo formato de teléfono en toda la base: +593XXXXXXXXX.
    telefono = normalizar_telefono(mensaje.telefono) or mensaje.telefono
    telefono_de_jose = normalizar_telefono(settings.jose_phone)

    # José no es un cliente: es quien da las órdenes. Su conversación no
    # se guarda como lead, y su respuesta no la escribe el vendedor.
    if telefono_de_jose and telefono == telefono_de_jose:
        orden = interpretar(mensaje.texto)

        if orden["accion"] == "pedir_numero":
            return {"reply": orden["respuesta"]}

        # Guardar el contacto que José señala y dejarlo listo para el
        # primer mensaje en la cola de salida.
        if db is not None:
            try:
                lead = obtener_o_crear_lead(
                    db, orden["telefono"], orden["nombre"], origen="jose"
                )

                if not puede_enviar_mas(db):
                    return {
                        "reply": (
                            f"Guardé a {orden['telefono']}, José, pero hoy ya "
                            "salieron los mensajes del día. Le escribo mañana."
                        )
                    }

                cuerpo = mensaje_inicial(orden["nombre"])
                forzar = bool(orden.get("forzar"))
                encolar(db, orden["telefono"], cuerpo, lead.id, forzar=forzar)
                logger.info("Contacto de José encolado (forzar=%s)", forzar)

                cuando = (
                    "Sale en menos de un minuto."
                    if forzar
                    else "Sale en horario de envío (8:00 a 20:00)."
                )
                return {
                    "reply": (
                        f"Listo, José. Guardé a {orden['telefono']} y le dejé el "
                        f"primer mensaje en la cola. {cuando}"
                    )
                }
            except Exception:  # noqa: BLE001
                logger.exception("No se pudo guardar el contacto de José")
                return {"reply": "No pude guardar el contacto. Reviso y le aviso."}

        return {"reply": "No tengo base de datos configurada para guardarlo."}

    # Guardar es importante, pero no puede tumbar la conversación:
    # si la base falla, el cliente igual recibe respuesta.
    lead_id: str | None = None
    anteriores: list[dict] = []

    if db is not None:
        try:
            lead = obtener_o_crear_lead(db, telefono, mensaje.nombre)
            lead_id = lead.id
            # El historial se lee ANTES de guardar el mensaje nuevo,
            # para no pasárselo dos veces al modelo.
            anteriores = historial(db, lead_id)
            guardar_mensaje(db, lead_id, "in", mensaje.texto, mensaje.mensaje_id)
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo registrar el mensaje entrante")

    respuesta = responder(anteriores, mensaje.texto)

    if lead_id:
        guardar_mensaje(db, lead_id, "out", respuesta)

    return {"reply": respuesta}

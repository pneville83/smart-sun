"""Webhooks: la puerta por donde entra el mundo exterior.

El puente de WhatsApp corre en el TV Box y llama aquí. Para que nadie más
pueda hacerlo, cada petición debe traer el secreto compartido.

El puente NO recibe llamadas: siempre inicia él. Así no hay puertos abiertos
en la casa de José.
"""

import hmac

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field

from app.config import settings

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

    # Paso 3: respuesta fija. El agente de verdad llega en el paso 4.
    # Devolver {"reply": null} significa "no contestes nada".
    return {"reply": f"Recibido: {mensaje.texto}"}

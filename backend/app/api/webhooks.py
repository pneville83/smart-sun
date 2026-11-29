"""Webhooks: la puerta por donde entra el mundo exterior.

El puente de WhatsApp corre en el TV Box y llama aquí. Para que nadie más
pueda hacerlo, cada petición debe traer el secreto compartido.

El puente NO recibe llamadas: siempre inicia él. Así no hay puertos abiertos
en la casa de José.
"""

import base64
import hmac
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from supabase import Client

from app.config import settings
from app.core.phones import normalizar_telefono
from app.db import get_db
from app.services import flow
from app.services.agent import conversar, mensaje_inicial
from app.services.conversations import (
    actualizar_lead,
    cargar_lead,
    guardar_mensaje,
    guardar_planilla,
    historial,
    obtener_o_crear_lead,
    tiene_planilla,
)
from app.services.outbox import encolar, puede_enviar_mas
from app.services.owner_commands import interpretar
from app.services.vision import extraer_planilla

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


class ArchivoEntrante(BaseModel):
    """Foto o PDF de la planilla de luz."""

    telefono: str = Field(alias="from")
    mime: str = Field(default="image/jpeg")
    datos: str = Field(description="Contenido en base64")
    nombre: str | None = Field(default=None)
    mensaje_id: str | None = Field(default=None, alias="message_id")

    model_config = {"populate_by_name": True}


def _autorizado(secreto: str) -> None:
    if not settings.webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="WEBHOOK_SECRET no configurado",
        )
    if not hmac.compare_digest(secreto, settings.webhook_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firma inválida",
        )


def _es_jose(telefono: str) -> bool:
    de_jose = normalizar_telefono(settings.jose_phone)
    return bool(de_jose) and telefono == de_jose


def _orden_de_jose(mensaje: str, db: Client | None) -> dict:
    """José no es un cliente: es quien da las órdenes."""
    orden = interpretar(mensaje)

    if orden["accion"] == "pedir_numero":
        return {"reply": orden["respuesta"]}

    if db is None:
        return {"reply": "No tengo base de datos configurada para guardarlo."}

    try:
        lead = obtener_o_crear_lead(
            db, orden["telefono"], orden["nombre"], origen="jose"
        )

        if not puede_enviar_mas(db):
            return {
                "reply": (
                    f"Guardé a {orden['telefono']}, José, pero hoy ya salieron "
                    "los mensajes del día. Le escribo mañana."
                )
            }

        forzar = bool(orden.get("forzar"))
        encolar(
            db,
            orden["telefono"],
            mensaje_inicial(orden["nombre"]),
            lead.id,
            forzar=forzar,
        )
        cuando = (
            "Sale en menos de un minuto."
            if forzar
            else "Sale en horario de envío (8:00 a 20:00)."
        )
        return {
            "reply": (
                f"Listo, José. Guardé a {orden['telefono']} y le dejé el primer "
                f"mensaje en la cola. {cuando}"
            )
        }
    except Exception:  # noqa: BLE001
        logger.exception("No se pudo guardar el contacto de José")
        return {"reply": "No pude guardar el contacto. Reviso y le aviso."}


@router.post("/whatsapp")
def whatsapp(
    mensaje: MensajeEntrante,
    x_webhook_secret: str = Header(default=""),
    db: Client | None = Depends(get_db),
) -> dict:
    _autorizado(x_webhook_secret)

    telefono = normalizar_telefono(mensaje.telefono) or mensaje.telefono
    if _es_jose(telefono):
        return _orden_de_jose(mensaje.texto, db)

    lead_id: str | None = None
    anteriores: list[dict] = []
    paso = "pedir_planilla"

    if db is not None:
        try:
            lead = obtener_o_crear_lead(db, telefono, mensaje.nombre)
            lead_id = lead.id
            # El historial se lee ANTES de guardar el mensaje nuevo,
            # para no pasárselo dos veces al modelo.
            anteriores = historial(db, lead_id)
            paso = flow.siguiente_paso(
                cargar_lead(db, lead_id), tiene_planilla(db, lead_id)
            )
            guardar_mensaje(db, lead_id, "in", mensaje.texto, mensaje.mensaje_id)
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo registrar el mensaje entrante")

    respuesta, datos = conversar(anteriores, mensaje.texto, paso)

    if lead_id and datos:
        actualizar_lead(
            db,
            lead_id,
            {
                "visit_requested": datos.get("visita_aceptada"),
                "address": datos.get("direccion"),
                "contact_phone": datos.get("telefono_contacto"),
            },
        )

    if lead_id:
        guardar_mensaje(db, lead_id, "out", respuesta)

    return {"reply": respuesta}


@router.post("/whatsapp/media")
def whatsapp_media(
    archivo: ArchivoEntrante,
    x_webhook_secret: str = Header(default=""),
    db: Client | None = Depends(get_db),
) -> dict:
    """Foto o PDF de la planilla: se lee y se guarda el consumo."""
    _autorizado(x_webhook_secret)

    telefono = normalizar_telefono(archivo.telefono) or archivo.telefono
    if _es_jose(telefono):
        return {"reply": "Recibí el archivo, José."}

    if db is None:
        return {"reply": "Gracias, recibí su archivo. En un momento le confirmo."}

    try:
        contenido = base64.b64decode(archivo.datos)
    except Exception:  # noqa: BLE001
        logger.warning("Archivo con base64 inválido")
        return {"reply": "No pude abrir el archivo. ¿Puede enviarlo de nuevo?"}

    # 10 MB: más que eso no es una planilla, es una foto sin comprimir.
    if len(contenido) > 10 * 1024 * 1024:
        return {"reply": "El archivo es muy grande. ¿Puede enviarlo más liviano?"}

    try:
        lead = obtener_o_crear_lead(db, telefono, archivo.nombre)
        datos = extraer_planilla(contenido, archivo.mime)

        if not datos:
            guardar_mensaje(db, lead.id, "in", "[archivo no legible]")
            respuesta = (
                "Gracias, pero no pude leer bien la planilla. ¿Puede enviarme otra "
                "foto donde se vea el consumo, con buena luz?"
            )
            guardar_mensaje(db, lead.id, "out", respuesta)
            return {"reply": respuesta}

        guardar_planilla(
            db,
            lead.id,
            datos["kwh_promedio"],
            datos.get("periodo"),
            datos.get("medidor"),
        )
        guardar_mensaje(db, lead.id, "in", "[planilla recibida]")
        logger.info("Planilla leída y guardada")

        respuesta = (
            f"Perfecto, ya la tengo. Leí un consumo de {datos['kwh_promedio']:.0f} kWh "
            "en su planilla. Con eso José puede dimensionar el sistema. ¿Le parece "
            "si coordinamos la visita técnica?"
        )
        guardar_mensaje(db, lead.id, "out", respuesta)
        return {"reply": respuesta}
    except Exception:  # noqa: BLE001
        logger.exception("Fallo el procesamiento de la planilla")
        return {"reply": "Recibí el archivo. En un momento le confirmo, gracias."}

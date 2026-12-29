"""Webhooks: la puerta por donde entra el mundo exterior.

El puente de WhatsApp corre en el TV Box y llama aquí. Para que nadie más
pueda hacerlo, cada petición debe traer el secreto compartido.

El puente NO recibe llamadas: siempre inicia él. Así no hay puertos abiertos
en la casa de José.
"""

import base64
import hmac
import logging
import re
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from supabase import Client

from app.config import settings
from app.core.phones import normalizar_telefono
from app.db import get_db
from app.services import flow
from app.services.agent import conversar, mensaje_inicial
from app.core.clock import ZONA_ECUADOR, ahora_ecuador
from app.services.agent import DIAS, MESES
from app.services.conversations import (
    actualizar_lead,
    cargar_lead,
    consumo_del_lead,
    guardar_mensaje,
    guardar_planilla,
    historial,
    lead_esperando_aprobacion,
    reprogramar_visita,
    ultima_visita,
    marcar_estado,
    obtener_o_crear_lead,
    tiene_planilla,
)
from app.services.outbox import encolar, puede_enviar_mas
from app.services.owner_commands import PATRON_NUMERO, interpretar, extraer_telefono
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


def _resumen_para_jose(ficha: dict, kwh: float | None) -> str:
    """Lo que José necesita para decidir si va o no."""
    lineas = ["Interesado listo para visita."]
    if ficha.get("full_name"):
        lineas.append(f"Nombre: {ficha['full_name']}")
    lineas.append(f"Teléfono: {ficha.get('phone')}")
    if kwh:
        lineas.append(f"Consumo: {kwh:.0f} kWh/mes")
    if ficha.get("address"):
        lineas.append(f"Dirección: {ficha['address']}")
    if ficha.get("contact_phone"):
        lineas.append(f"Contacto: {ficha['contact_phone']}")
    lineas.append("Responda SÍ con día y hora (ej. SÍ 02/12 10:00) o NO para descartar.")
    return "\n".join(lineas)


def _fecha_de_la_orden(orden: dict) -> datetime | None:
    """Convierte "2/12 10:00" en una fecha real de Ecuador.

    Si el día ya pasó este año, se asume el próximo: José no agenda en el pasado.
    """
    if not orden.get("dia") or not orden.get("mes"):
        return None
    try:
        ahora = ahora_ecuador()
        anio = ahora.year
        fecha = datetime(anio, orden["mes"], orden["dia"], orden.get("hora") or 9,
                         orden.get("minuto") or 0, tzinfo=ZONA_ECUADOR)
        if fecha < ahora:
            fecha = fecha.replace(year=anio + 1)
        return fecha
    except ValueError:
        return None


def _texto_de_la_fecha(fecha: datetime) -> str:
    return (
        f"{DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]} "
        f"a las {fecha.hour:02d}:{fecha.minute:02d}"
    )


def _responder_aprobacion(confirmar: bool, db: Client, orden: dict) -> dict:
    pendiente = lead_esperando_aprobacion(db)
    if not pendiente:
        return {"reply": "No hay ninguna visita pendiente de aprobar."}

    if not confirmar:
        marcar_estado(db, pendiente["id"], "descartado")
        return {"reply": f"Descartado. No le confirmo nada a {pendiente['phone']}."}

    fecha = _fecha_de_la_orden(orden)
    if not fecha:
        return {
            "reply": (
                "¿Para qué día y hora? Responda, por ejemplo: "
                "SÍ 02/12 10:00"
            )
        }

    marcar_estado(db, pendiente["id"], "visita_confirmada")
    db.table("visits").insert(
        {
            "lead_id": pendiente["id"],
            "scheduled_at": fecha.isoformat(),
            "status": "confirmada",
            "notes": "Agendada por WhatsApp, confirmada por José",
        }
    ).execute()

    encolar(
        db,
        pendiente["phone"],
        f"José confirmó su visita para el {_texto_de_la_fecha(fecha)}. "
        "Si necesita cambiarla, escríbanos por aquí.",
        pendiente["id"],
        forzar=True,
    )
    return {"reply": f"Agendado. Le avisé a {pendiente['phone']}."}


def _orden_de_jose(mensaje: str, db: Client | None) -> dict:
    """José no es un cliente: es quien da las órdenes."""
    orden = interpretar(mensaje)

    if db is None:
        return {"reply": "No tengo base de datos configurada para hacer eso."}

    if orden["accion"] in ("confirmar_visita", "rechazar_visita"):
        try:
            return _responder_aprobacion(orden["accion"] == "confirmar_visita", db, orden)
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo procesar la aprobación")
            return {"reply": "No pude procesarlo. Reviso y le aviso."}

    if orden["accion"] == "pedir_numero":
        return {"reply": orden["respuesta"]}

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


_AFIRMA = re.compile(
    r"^\s*(si|sí|ok|dale|claro|perfecto|va|de acuerdo|correcto|exacto|sip)\b", re.IGNORECASE
)


def _telefono_del_texto(texto: str) -> tuple[str | None, str | None]:
    """(número normalizado, texto original) del primer teléfono ecuatoriano válido.

    Se exige un formato ecuatoriano reconocible para no confundir 'manzana 18'
    con un número extranjero.
    """
    for coincidencia in re.finditer(PATRON_NUMERO, texto):
        crudo = coincidencia.group(0)
        digitos = re.sub(r"\D", "", crudo)

        # El número puede venir pegado al final de un texto que empieza con
        # dígitos ("mz18 v2 0995293871"). Se prueba el sufijo válido.
        for largo, prefijo in ((12, "593"), (10, "0"), (9, "9")):
            if len(digitos) >= largo and digitos[-largo:].startswith(prefijo):
                sufijo_digitos = digitos[-largo:]
                # Reconstruir el texto original de ese sufijo para quitarlo.
                contados = 0
                desde = len(crudo)
                for i in range(len(crudo) - 1, -1, -1):
                    if crudo[i].isdigit():
                        contados += 1
                        if contados == largo:
                            desde = i
                            break
                crudo_util = crudo[desde:]
                normalizado = normalizar_telefono(sufijo_digitos)
                if normalizado:
                    return normalizado, crudo_util
    return None, None


def _datos_del_texto(texto: str, paso: str, datos: dict) -> dict:
    """Extrae dirección y teléfono del mensaje sin depender del modelo.

    DeepSeek a veces devuelve texto plano en lugar del JSON pedido; si los datos
    del cliente dependieran de eso, se perderían en silencio. Esto los saca de
    forma determinista.
    """
    datos = dict(datos or {})
    telefono, crudo = _telefono_del_texto(texto)

    if paso == "pedir_direccion" and not datos.get("direccion"):
        resto = texto.replace(crudo, "").strip(" ,.-") if crudo else texto.strip(" ,.-")
        # Una dirección razonable: algo más que "sí", con letras.
        if len(resto) >= 6 and any(c.isalpha() for c in resto) and not _AFIRMA.match(resto):
            datos["direccion"] = resto
        if telefono:
            datos["telefono_contacto"] = telefono

    if paso == "confirmar_telefono" and not datos.get("telefono_contacto"):
        if _AFIRMA.match(texto):
            datos["telefono_contacto"] = "MISMO"
        elif telefono:
            datos["telefono_contacto"] = telefono

    if paso == "preguntar_visita" and not datos.get("visita_aceptada"):
        if _AFIRMA.match(texto):
            datos["visita_aceptada"] = True

    return datos


def _resolver_contacto(valor: str | None, telefono_lead: str) -> str | None:
    """Traduce lo que devolvió el modelo a un número utilizable.

    El cliente puede decir "el mismo" y el modelo devuelve MISMO: en ese caso
    el teléfono de contacto es el de la conversación.
    """
    if not valor:
        return None
    if str(valor).strip().upper().startswith("MISMO"):
        return telefono_lead
    return normalizar_telefono(valor) or valor


def _avisar_a_jose_si_completo(db: Client, lead_id: str, respuesta: str) -> str:
    """Si con este mensaje se completaron los datos, avisa a José AHORA.

    Antes se avisaba en el mensaje siguiente: si el cliente no volvía a
    escribir, José no se enteraba nunca.
    """
    try:
        ficha = cargar_lead(db, lead_id)
        paso = flow.siguiente_paso(ficha, tiene_planilla(db, lead_id))

        if paso != "avisar_jose" or ficha.get("status") == "esperando_aprobacion":
            return respuesta

        telefono_jose = normalizar_telefono(settings.jose_phone) or settings.jose_phone
        if not telefono_jose:
            return respuesta

        encolar(
            db,
            telefono_jose,
            _resumen_para_jose(ficha, consumo_del_lead(db, lead_id)),
            forzar=True,
        )
        marcar_estado(db, lead_id, "esperando_aprobacion")
        logger.info("Aviso encolado para José (%s)", telefono_jose)

        return (
            "Perfecto, ya tengo sus datos: consumo, dirección y teléfono. "
            "José le confirma el día y la hora en breve."
        )
    except Exception:  # noqa: BLE001
        logger.exception("No se pudo avisar a José")
        return respuesta


def _reprogramar_si_pide_cambio(
    db: Client, lead_id: str, texto: str, respuesta: str
) -> str:
    """Si el cliente da una fecha nueva sobre una visita agendada, la mueve."""
    try:
        from app.services.owner_commands import PATRON_FECHA

        coincidencia = PATRON_FECHA.search(texto)
        if not coincidencia:
            return respuesta

        fecha = _fecha_de_la_orden(
            {
                "dia": int(coincidencia.group(1)),
                "mes": int(coincidencia.group(2)),
                "hora": int(coincidencia.group(3)) if coincidencia.group(3) else 9,
                "minuto": int(coincidencia.group(4)) if coincidencia.group(4) else 0,
            }
        )
        if not fecha:
            return respuesta

        visita = ultima_visita(db, lead_id)
        if not visita:
            return respuesta

        reprogramar_visita(db, visita["id"], fecha.isoformat())
        logger.info("Visita reprogramada")

        telefono_jose = normalizar_telefono(settings.jose_phone) or settings.jose_phone
        if telefono_jose:
            encolar(
                db,
                telefono_jose,
                f"El cliente movió su visita al {_texto_de_la_fecha(fecha)}. "
                "Si no puede, escríbale usted.",
                forzar=True,
            )

        return (
            f"Listo, su visita quedó para el {_texto_de_la_fecha(fecha)}. "
            "José está al tanto."
        )
    except Exception:  # noqa: BLE001
        logger.exception("No se pudo reprogramar la visita")
        return respuesta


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
    ficha: dict = {}
    paso = "pedir_planilla"

    if db is not None:
        try:
            lead = obtener_o_crear_lead(db, telefono, mensaje.nombre)
            lead_id = lead.id
            # El historial se lee ANTES de guardar el mensaje nuevo,
            # para no pasárselo dos veces al modelo.
            anteriores = historial(db, lead_id)
            ficha = cargar_lead(db, lead_id)
            con_planilla = tiene_planilla(db, lead_id)
            paso = flow.siguiente_paso(ficha, con_planilla)
            # Visible en la terminal: qué paso eligió y con qué datos.
            logger.info(
                "paso=%s planilla=%s estado=%s direccion=%s telefono=%s",
                paso,
                con_planilla,
                ficha.get("status"),
                bool(ficha.get("address")),
                bool(ficha.get("contact_phone")),
            )
            guardar_mensaje(db, lead_id, "in", mensaje.texto, mensaje.mensaje_id)
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo registrar el mensaje entrante")

    respuesta, datos = conversar(anteriores, mensaje.texto, paso)
    datos = _datos_del_texto(mensaje.texto, paso, datos)

    if lead_id and datos:
        actualizar_lead(
            db,
            lead_id,
            {
                "visit_requested": datos.get("visita_aceptada"),
                "address": datos.get("direccion"),
                "contact_phone": _resolver_contacto(
                    datos.get("telefono_contacto"), ficha.get("phone", "")
                ),
            },
        )

    # Visita ya agendada: si el cliente propone otra fecha, se mueve.
    if lead_id and paso == "visita_confirmada":
        respuesta = _reprogramar_si_pide_cambio(db, lead_id, mensaje.texto, respuesta)

    # Si con este mensaje quedaron todos los datos, José se entera ahora.
    if lead_id:
        respuesta = _avisar_a_jose_si_completo(db, lead_id, respuesta)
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

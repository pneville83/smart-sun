"""Conversaciones: guardar lo que pasa, aunque el agente cambie mañana.

Dos operaciones, ambas idempotentes:
- obtener_o_crear_lead: un teléfono, un interesado.
- guardar_mensaje: no duplica si el puente reintenta.
"""

import logging

from supabase import Client

logger = logging.getLogger(__name__)


class Lead:
    def __init__(self, id_: str, nuevo: bool) -> None:
        self.id = id_
        self.nuevo = nuevo


def obtener_o_crear_lead(
    db: Client,
    telefono: str,
    nombre: str | None = None,
    origen: str = "whatsapp",
) -> Lead:
    existente = (
        db.table("leads").select("id").eq("phone", telefono).limit(1).execute()
    )
    if existente.data:
        return Lead(existente.data[0]["id"], nuevo=False)

    creado = (
        db.table("leads")
        .insert(
            {
                "phone": telefono,
                "full_name": nombre,
                "source": origen,
                "status": "nuevo",
            }
        )
        .execute()
    )
    logger.info("Lead creado (%s)", origen)
    return Lead(creado.data[0]["id"], nuevo=True)


def guardar_mensaje(
    db: Client,
    lead_id: str,
    direccion: str,
    texto: str,
    external_id: str | None = None,
    canal: str = "whatsapp",
) -> None:
    datos = {
        "lead_id": lead_id,
        "direction": direccion,
        "body": texto,
        "channel": canal,
    }
    if external_id:
        datos["external_id"] = external_id

    try:
        db.table("messages").insert(datos).execute()
    except Exception as error:  # noqa: BLE001
        # Un mensaje duplicado (mismo external_id) lanza error de unicidad.
        # No debe tumbar la conversación: se registra y se sigue.
        logger.warning("No se pudo guardar el mensaje: %s", type(error).__name__)


def historial(db: Client, lead_id: str, limite: int = 10) -> list[dict]:
    """Últimos mensajes en formato de conversación, del más viejo al más nuevo.

    Se limita a propósito: más contexto cuesta más dinero y no mejora la charla
    de WhatsApp, donde lo que importa son los últimos turnos.
    """
    respuesta = (
        db.table("messages")
        .select("direction,body")
        .eq("lead_id", lead_id)
        .order("created_at", desc=True)
        .limit(limite)
        .execute()
    )

    mensajes = list(reversed(respuesta.data or []))
    # Un mensaje vacío en el historial envenena todas las llamadas siguientes:
    # el modelo imita el vacío. Se filtra.
    return [
        {
            "role": "user" if m["direction"] == "in" else "assistant",
            "content": m["body"],
        }
        for m in mensajes
        if (m.get("body") or "").strip()
    ]


def cargar_lead(db: Client, lead_id: str) -> dict:
    """Datos del interesado que la conversación necesita."""
    respuesta = (
        db.table("leads")
        .select("id,full_name,phone,address,contact_phone,visit_requested,status")
        .eq("id", lead_id)
        .limit(1)
        .execute()
    )
    return (respuesta.data or [{}])[0]


def tiene_planilla(db: Client, lead_id: str) -> bool:
    respuesta = (
        db.table("bills").select("id").eq("lead_id", lead_id).limit(1).execute()
    )
    return bool(respuesta.data)


def guardar_planilla(
    db: Client,
    lead_id: str,
    kwh: float,
    periodo: str | None,
    medidor: str | None,
    fuente: str = "gemini",
) -> None:
    db.table("bills").insert(
        {
            "lead_id": lead_id,
            "kwh_promedio": kwh,
            "periodo": periodo,
            "medidor": medidor,
            "fuente": fuente,
        }
    ).execute()


def actualizar_lead(db: Client, lead_id: str, cambios: dict) -> None:
    limpio = {k: v for k, v in cambios.items() if v}
    if limpio:
        db.table("leads").update(limpio).eq("id", lead_id).execute()


def marcar_estado(db: Client, lead_id: str, estado: str) -> None:
    db.table("leads").update({"status": estado}).eq("id", lead_id).execute()


def lead_esperando_aprobacion(db: Client) -> dict | None:
    """El más reciente que quedó a la espera del visto bueno de José."""
    respuesta = (
        db.table("leads")
        .select("id,full_name,phone,address,contact_phone")
        .eq("status", "esperando_aprobacion")
        .order("updated_at", desc=True)
        .limit(1)
        .execute()
    )
    return (respuesta.data or [None])[0]


def consumo_del_lead(db: Client, lead_id: str) -> float | None:
    respuesta = (
        db.table("bills")
        .select("kwh_promedio")
        .eq("lead_id", lead_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    filas = respuesta.data or []
    return filas[0]["kwh_promedio"] if filas else None


def ultima_visita(db: Client, lead_id: str) -> dict | None:
    respuesta = (
        db.table("visits")
        .select("id,scheduled_at,status")
        .eq("lead_id", lead_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    return (respuesta.data or [None])[0]


def reprogramar_visita(db: Client, visita_id: str, nueva_fecha: str) -> None:
    db.table("visits").update(
        {"scheduled_at": nueva_fecha, "status": "reprogramada"}
    ).eq("id", visita_id).execute()

"""El orden de la conversación, decidido por código.

El modelo no elige qué preguntar: sería capaz de pedir la dirección antes del
consumo, o de agendar sin planilla. Aquí se calcula qué falta y se le dice al
modelo cuál es el objetivo de ESTE mensaje.

Orden del negocio:
    planilla → interés en la visita → dirección → teléfono → avisar a José
"""

PASOS = {
    "pedir_planilla": (
        "Todavía no tiene la planilla de luz. Pídale una FOTO o un PDF de su "
        "planilla y explíquele para qué sirve: para saber su consumo y "
        "dimensionar bien el sistema. No avance a otro tema."
    ),
    "preguntar_visita": (
        "Ya tiene la planilla. Ahora pregúntele si le gustaría que José haga una "
        "visita técnica para levantar los requerimientos del sitio: espacio "
        "disponible, estructura, punto de conexión y condiciones de instalación, "
        "y así confirmar el dimensionamiento. Una sola pregunta. No hables del "
        "techo como si fuera lo único que se revisa."
    ),
    "pedir_direccion": (
        "Aceptó la visita. Pídale la dirección exacta donde sería la visita. "
        "Una sola pregunta, sin pedir nada más."
    ),
    "confirmar_telefono": (
        "Ya tiene la dirección. Confirme si el equipo técnico debe llamar a este "
        "mismo número de WhatsApp o si prefiere otro. Una sola pregunta. Si el "
        "cliente responde que es el mismo, no insista con otro número."
    ),
    "avisar_jose": (
        "Ya tiene todo: planilla, dirección y teléfono. Avísele que le pasa los "
        "datos a José para confirmar el día y la hora, y que en breve le "
        "confirman por aquí. No prometa una fecha concreta."
    ),
    "esperando_jose": (
        "Ya están todos los datos y José está confirmando la fecha. Si el cliente "
        "escribe, dígale que en breve le confirman el día y la hora. NO vuelva a "
        "pedir planilla, dirección ni teléfono, y no se despida como si la "
        "conversación hubiera terminado."
    ),
    "visita_confirmada": (
        "La visita ya está agendada. Si el cliente pide CAMBIARLA, pídale el "
        "nuevo día y hora en formato DD/MM HH:MM (por ejemplo 05/12 15:00) y no "
        "prometa nada hasta tenerlos. Si solo tiene dudas, respóndalas y confirme "
        "que José asistirá el día acordado. No vuelva a pedir datos del sitio."
    ),
}


def siguiente_paso(lead: dict, tiene_planilla: bool) -> str:
    """Devuelve la clave del paso pendiente.

    El estado manda: si ya se avisó a José o la visita está confirmada, no se
    vuelve a pedir nada aunque falte un dato.
    """
    estado = lead.get("status")
    if estado == "visita_confirmada":
        return "visita_confirmada"
    if estado == "esperando_aprobacion":
        return "esperando_jose"

    if not tiene_planilla:
        return "pedir_planilla"
    if not lead.get("visit_requested"):
        return "preguntar_visita"
    if not lead.get("address"):
        return "pedir_direccion"
    if not lead.get("contact_phone"):
        return "confirmar_telefono"
    return "avisar_jose"


def instruccion(paso: str) -> str:
    return PASOS.get(paso, PASOS["pedir_planilla"])

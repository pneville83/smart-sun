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
        "mismo número de WhatsApp o si prefiere otro. Una sola pregunta."
    ),
    "avisar_jose": (
        "Ya tiene todo: planilla, dirección y teléfono. Avísele que le pasa los "
        "datos a José para confirmar el día y la hora, y que en breve le "
        "confirman por aquí. No prometa una fecha concreta."
    ),
}


def siguiente_paso(lead: dict, tiene_planilla: bool) -> str:
    """Devuelve la clave del paso pendiente."""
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

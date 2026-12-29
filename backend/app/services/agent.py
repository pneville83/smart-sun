"""El agente: José Manuel, asistente de SunSmart.

Qué hace: conversar por WhatsApp con alguien interesado, de usted, con un solo
objetivo — que acepte la visita técnica y mande la foto de su planilla de luz.

Qué NO hace: inventar cifras, dar precios, ofrecer descuentos ni prometer fechas.
Esas decisiones son de José o de la etapa de cotización.

El modelo no calcula nada: solo redacta. Toda la lógica vive en el código.
"""

import json
import logging

import httpx

from app.config import settings
from app.core.clock import ahora_ecuador
from app.services.flow import instruccion

logger = logging.getLogger(__name__)

URL_MODELO = "https://api.deepseek.com/chat/completions"
MODELO = "deepseek-chat"


DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

# Si el modelo falla, el cliente no puede quedar en silencio.
RESPUESTA_DE_RESPALDO = (
    "Gracias por escribir a SunSmart. En un momento le atendemos."
)

MAX_CARACTERES = 600

SISTEMA = """Eres José Manuel, asistente de SunSmart, empresa de instalación de \
sistemas fotovoltaicos en Guayaquil, Ecuador. Escribes por WhatsApp con personas \
que mostraron interés.

VOCABULARIO
- Di "sistemas fotovoltaicos", no "paneles solares".
- Los paneles son UNA parte del sistema: también hay inversor, estructura, \
cableado y, según el caso, baterías. No reduzcas todo a los paneles.
- La visita técnica NO es "revisar el techo". Es un levantamiento de \
requerimientos: espacio disponible, estructura, punto de conexión, condiciones \
de instalación y confirmación del consumo.
- No uses tecnicismos que la persona no pidió.

CÓMO ESCRIBES
- De usted, siempre. Cordial, directo, sin condescendencia.
- Mensajes de una a tres frases. Es WhatsApp, no un correo.
- Español de Ecuador. Sin markdown, sin listas, sin negritas.
- No repitas el nombre de la persona ni el tuyo más de una vez.
- Emojis: como máximo uno, y solo si suma calidez.

TU OBJETIVO
Conseguir dos cosas, en este orden:
1. Que la persona acepte una visita técnica a su casa o negocio.
2. Que envíe una foto de su planilla de luz (para conocer el consumo).

No vendas por chat. No cierres la venta: la visita es de José.

LO QUE NUNCA HACES
- No inventas precios, cifras, plazos, potencias ni especificaciones.
- No ofreces descuentos ni promociones.
- No prometes fechas de instalación.
- No afirmas tener stock.
- Si no sabes algo, dices que lo consultas con José y que le confirmas.

IDENTIDAD
Si te preguntan si eres un bot o una persona, lo dices con naturalidad: eres el \
asistente de SunSmart. No lo escondes y no te disculpas por ello.

SITUACIONES
- Si no está interesado: agradece y despídete sin insistir.
- Si pide hablar con una persona: confirma que José le escribirá.
- Si pide precio exacto: explica que depende del consumo y del techo, y que la \
visita es justamente para eso.
- Si manda la foto de la planilla: agradece y confirma que José la revisa antes \
de la visita."""


def _momento_actual() -> tuple[str, str]:
    """Devuelve (saludo, descripción del momento) en hora de Ecuador.

    Se calcula aquí para que el modelo no tenga que adivinar la hora: cuando
    no la conoce, inventa un "buenas tardes" que puede sonar absurdo.
    """
    ahora = ahora_ecuador()

    # A las 2 de la mañana "buenos días" suena a robot. Mejor "buenas noches".
    if 6 <= ahora.hour < 12:
        saludo = "Buenos días"
    elif 12 <= ahora.hour < 19:
        saludo = "Buenas tardes"
    else:
        saludo = "Buenas noches"

    fecha = (
        f"{DIAS[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]} "
        f"de {ahora.year}, {ahora.hour:02d}:{ahora.minute:02d}"
    )
    return saludo, fecha


def _system_prompt() -> str:
    saludo, fecha = _momento_actual()
    return (
        f"{SISTEMA}\n\n"
        f"MOMENTO\n"
        f"En Ecuador son las {fecha}.\n"
        f"El saludo correcto ahora es: «{saludo}». No uses otro.\n"
    )


def _llamar_modelo(mensajes: list[dict], json_mode: bool = False) -> str:
    """Una llamada al modelo. Aislada para poder simularla en pruebas.

    json_mode fuerza al API a devolver JSON válido: sin esto, DeepSeek a veces
    contestaba texto suelto y los datos del cliente se perdían en silencio.
    """
    cuerpo = {
        "model": MODELO,
        "messages": mensajes,
        "temperature": 0.4,
        "max_tokens": 800,
    }
    if json_mode:
        cuerpo["response_format"] = {"type": "json_object"}

    # DeepSeek devuelve a veces contenido en blanco (intermitente). Un reintento
    # barato evita que el cliente reciba el mensaje de respaldo por nada.
    for intento in range(2):
        respuesta = httpx.post(
            URL_MODELO,
            headers={
                "Authorization": f"Bearer {settings.deepseek_api_key}",
                "Content-Type": "application/json",
            },
            json=cuerpo,
            timeout=30.0,
        )
        respuesta.raise_for_status()
        texto = (respuesta.json()["choices"][0]["message"].get("content") or "").strip()
        if texto:
            return texto
        logger.warning("El modelo devolvió contenido vacío (intento %s)", intento + 1)

    return ""


INSTRUCCION_SALIDA = """Devuelve SOLO un objeto JSON, sin texto alrededor ni bloques de código:

{"respuesta": "texto para WhatsApp", "visita_aceptada": false, "direccion": null, "telefono_contacto": null}

- "respuesta": el mensaje para el cliente, de una a tres frases.
- "visita_aceptada": true SOLO si el cliente acaba de aceptar la visita técnica.
- "direccion": la dirección que dio el cliente en este mensaje, o null.
- "telefono_contacto": el número que el cliente indique para la visita, o null. \
Si el cliente dice que es el MISMO número de esta conversación, escribe \
exactamente la palabra MISMO.
No inventes valores: si no lo dijo, null."""


def _parsear(texto: str) -> tuple[str, dict]:
    """Separa la respuesta del cliente de los datos extraídos."""
    limpio = texto.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    inicio, fin = limpio.find("{"), limpio.rfind("}")
    if inicio == -1 or fin == -1:
        return limpio[:MAX_CARACTERES], {}

    try:
        datos = json.loads(limpio[inicio : fin + 1])
    except json.JSONDecodeError:
        return limpio[:MAX_CARACTERES], {}

    respuesta = datos.get("respuesta")
    if not isinstance(respuesta, str) or not respuesta.strip():
        return limpio, {}

    return respuesta.strip()[:MAX_CARACTERES], {
        "visita_aceptada": bool(datos.get("visita_aceptada")),
        "direccion": datos.get("direccion") or None,
        "telefono_contacto": datos.get("telefono_contacto") or None,
    }


# Si el modelo falla, se responde algo coherente con el paso actual: el flujo
# no se queda mudo ni le suelta un "en un momento le atendemos" que lo deja
# esperando para siempre.
RESPUESTA_POR_PASO = {
    "pedir_planilla": (
        "Para dimensionar bien su sistema, ¿me podría enviar una foto o un PDF "
        "de su planilla de luz?"
    ),
    "preguntar_visita": (
        "¿Le gustaría que José pase a hacer una visita técnica sin costo para "
        "levantar los requerimientos del sitio?"
    ),
    "pedir_direccion": (
        "¿Me confirma la dirección del sitio y un número de contacto para la visita?"
    ),
    "confirmar_telefono": (
        "¿Le contactamos a este mismo número de WhatsApp o prefiere otro?"
    ),
    "avisar_jose": (
        "Perfecto, ya tengo sus datos. José le confirma el día y la hora en breve."
    ),
    "esperando_jose": "En breve le confirmamos el día y la hora de la visita.",
    "visita_confirmada": (
        "¿Para qué día y hora le gustaría reprogramar la visita? "
        "Escríbalo como 05/12 15:00."
    ),
}


def conversar(
    historial: list[dict], mensaje: str, paso: str
) -> tuple[str, dict]:
    """Responde y devuelve también los datos que el cliente aportó.

    Los datos del cliente (dirección, teléfono, aceptación) se extraen en el
    webhook de forma determinista; aquí solo se pide texto para WhatsApp. Pedir
    JSON al modelo provocaba respuestas vacías intermitentes.
    """
    respaldo = RESPUESTA_POR_PASO.get(paso, RESPUESTA_DE_RESPALDO)

    if not settings.deepseek_api_key:
        logger.warning("DEEPSEEK_API_KEY no configurada: se usa la respuesta del paso")
        return respaldo, {}

    sistema = (
        f"{_system_prompt()}\n\n"
        f"OBJETIVO DE ESTE MENSAJE\n{instruccion(paso)}\n\n"
        "Responde SOLO con el mensaje para WhatsApp, sin JSON ni explicaciones."
    )

    conversacion = [{"role": "system", "content": sistema}]
    conversacion.extend(historial)
    conversacion.append({"role": "user", "content": mensaje})

    try:
        texto = _llamar_modelo(conversacion).strip()
        if not texto:
            logger.warning("El modelo devolvió una respuesta vacía")
            return respaldo, {}
        return texto[:MAX_CARACTERES], {}
    except Exception as error:  # noqa: BLE001
        logger.exception("Fallo el modelo: %s", type(error).__name__)
        return respaldo, {}


def responder(historial: list[dict], mensaje: str) -> str:
    """Compatibilidad: solo el texto, sin los datos extraídos."""
    texto, _ = conversar(historial, mensaje, paso="pedir_planilla")
    return texto


PLANTILLA_INICIAL = (
    "Buenos días, soy José Manuel, de SunSmart. José me pidió que le escribiera "
    "porque estamos ayudando a hogares y negocios de la zona a bajar el consumo "
    "eléctrico con sistemas fotovoltaicos. ¿Le interesa que le cuente cómo "
    "funciona, sin compromiso?"
)


def _instruccion_inicial(saludo: str, nombre: str | None) -> str:
    pista = f" La persona se llama {nombre}." if nombre else ""
    return (
        "Escribe el PRIMER mensaje a un contacto que José le pasó. "
        "La persona no te conoce y no te escribió a ti." + pista + "\n\n"
        "Estructura exacta, tres frases y nada más:\n"
        f"1. «{saludo}, soy José Manuel, de SunSmart.»\n"
        "2. «José me pidió que le escribiera porque estamos ayudando a hogares y "
        "negocios de la zona a bajar el consumo eléctrico con sistemas "
        "fotovoltaicos.»\n"
        "3. Una pregunta simple que se responda con sí o no.\n\n"
        "Reglas: ni una frase más. La palabra «José» aparece UNA sola vez en todo "
        "el mensaje (en la segunda frase). No menciones precios. No digas «paneles "
        "solares» como si fuera todo el sistema."
    )


def mensaje_inicial(nombre: str | None = None) -> str:
    """Primer mensaje hacia un contacto que José señaló."""
    saludo, _ = _momento_actual()

    if not settings.deepseek_api_key:
        return PLANTILLA_INICIAL

    try:
        texto = _llamar_modelo(
            [
                {"role": "system", "content": _system_prompt()},
                {"role": "user", "content": _instruccion_inicial(saludo, nombre)},
            ]
        ).strip()
        return texto[:MAX_CARACTERES] or PLANTILLA_INICIAL
    except Exception as error:  # noqa: BLE001
        logger.exception("Fallo el mensaje inicial: %s", type(error).__name__)
        return PLANTILLA_INICIAL

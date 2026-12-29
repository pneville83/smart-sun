"""Visión: leer la planilla de luz.

Recibe una foto o un PDF y devuelve el consumo, el período y el número de
medidor. El modelo EXTRAE texto, no calcula nada: la potencia y el ahorro
salen de fórmulas en el código.

Proveedor: Google Gemini (capa gratuita suficiente para el volumen de SunSmart).
"""

import base64
import json
import logging
import re

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MODELO_POR_DEFECTO = "gemini-2.5-flash"

INSTRUCCION = """Analiza esta planilla de energía eléctrica de Ecuador y devuelve \
SOLO un JSON, sin explicaciones ni bloques de código, con esta forma:

{"kwh_promedio": 350.5, "periodo": "octubre 2026", "medidor": "1234567"}

Reglas:
- kwh_promedio: el consumo del período en kWh, como número. Si aparece un \
histórico de varios meses, devuelve el promedio de los meses visibles.
- periodo: el mes o rango al que corresponde el consumo.
- medidor: el número de medidor o de cuenta si aparece.
- Si un dato no se ve, usa null. No inventes cifras.
- Si la imagen no es una planilla de luz, devuelve {"error": "no es una planilla"}.
"""


def _limpiar_json(texto: str) -> dict:
    """El modelo a veces envuelve el JSON en ```json ... ```. Se limpia."""
    limpio = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.MULTILINE).strip()
    inicio = limpio.find("{")
    fin = limpio.rfind("}")
    if inicio == -1 or fin == -1:
        raise ValueError("respuesta sin JSON")
    return json.loads(limpio[inicio : fin + 1])


def extraer_planilla(contenido: bytes, mime: str = "image/jpeg") -> dict | None:
    """Devuelve {"kwh_promedio", "periodo", "medidor"} o None si no se pudo."""
    if not settings.gemini_api_key:
        logger.warning("GEMINI_API_KEY no configurada: no se puede leer la planilla")
        return None

    modelo = settings.gemini_model or MODELO_POR_DEFECTO
    cuerpo = {
        "contents": [
            {
                "parts": [
                    {"text": INSTRUCCION},
                    {
                        "inline_data": {
                            "mime_type": mime,
                            "data": base64.b64encode(contenido).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0,
            # 300 se quedaba corto y truncaba el JSON a medias.
            "maxOutputTokens": 800,
            # Obliga al modelo a devolver JSON válido, sin explicaciones.
            "responseMimeType": "application/json",
        },
    }

    # Gemini devuelve 503 occasionalmente ("sobrecarga"): un reintento evita
    # decirle al cliente que su PDF no se lee cuando el servicio estaba caído.
    datos = None
    for intento in range(2):
        try:
            respuesta = httpx.post(
                f"{URL_BASE}/{modelo}:generateContent",
                params={"key": settings.gemini_api_key},
                json=cuerpo,
                timeout=60.0,
            )
            respuesta.raise_for_status()
            texto = respuesta.json()["candidates"][0]["content"]["parts"][0]["text"]
            datos = _limpiar_json(texto)
            break
        except Exception as error:  # noqa: BLE001
            logger.warning(
                "Fallo la lectura de la planilla (intento %s): %s",
                intento + 1,
                type(error).__name__,
            )
    if datos is None:
        return None

    if datos.get("error"):
        logger.info("El modelo dice que no es una planilla: %s", datos.get("error"))
        return None

    kwh = datos.get("kwh_promedio")
    if not isinstance(kwh, (int, float)) or kwh <= 0:
        # Sin consumo no hay nada que calcular; mejor pedirla de nuevo.
        logger.warning("Planilla sin consumo utilizable: %s", json.dumps(datos)[:200])
        return None

    return {
        "kwh_promedio": float(kwh),
        "periodo": datos.get("periodo"),
        "medidor": datos.get("medidor"),
    }

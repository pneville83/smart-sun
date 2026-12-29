"""Marketing SunSmart: el Director y los primeros borradores de contenido.

Esta primera parte no publica ni envía nada a clientes. Arma el plan semanal,
guarda los borradores para que José los apruebe y le avisa con un resumen.
La publicación por API llega cuando existan las cuentas y sus tokens.
"""

import logging
from datetime import timedelta

from supabase import Client

from app.config import settings
from app.core.clock import ahora_ecuador
from app.core.phones import normalizar_telefono
from app.services.outbox import encolar

logger = logging.getLogger(__name__)

PLATAFORMAS = ("facebook", "instagram", "x", "tiktok")

# Titulares cortos para la pieza gráfica (el Creativo los usa).
HEADLINES = {
    "dia1-consumo": "Antes de comprar paneles, mire su factura",
    "dia2-que-es-fotovoltaico": "No es solo paneles: es todo un sistema",
    "dia3-hibrido": "Empiece con un sistema y amplíelo",
    "dia4-instalacion": "Así queda una instalación terminada",
    "dia5-visita-tecnica": "La visita técnica revisa todo el sistema",
    "dia6-comunidad-tecnicos": "Aprender también es parte del trabajo",
    "dia7-empresas": "Tu negocio, tu consumo, tu decisión",
}

# Siete ideas base. Cada una se adapta a la plataforma. Sin cifras inventadas
# y sin datos de contacto que todavía no estén confirmados.
IDEAS = [
    {
        "clave": "dia1-consumo",
        "media_hint": "Foto de un recibo de luz o un sistema instalado; texto sobre consumo.",
        "facebook": (
            "¿Sabía que en Guayaquil el aire acondicionado suele ser uno de los "
            "mayores consumos de una casa? Antes de hablar de paneles, conviene "
            "entender el consumo. Con su planilla de luz podemos revisar cuánto "
            "gasta al mes y qué sistema fotovoltaico tendría sentido. "
            "Escríbanos si quiere que lo revisemos con usted."
        ),
        "instagram": (
            "El primer paso no es comprar paneles: es entender cuánto consume su casa. "
            "Con su planilla de luz revisamos el consumo y le proponemos un sistema "
            "fotovoltaico a la medida.\n\n#SunSmart #EnergiaSolar #Guayaquil #AhorroEnergetico"
        ),
        "x": (
            "El aire acondicionado puede explicar buena parte de su factura de luz. "
            "Antes de elegir paneles, mire su consumo real. Con su planilla le decimos "
            "qué sistema tiene sentido. #SunSmart #EnergiaSolar"
        ),
        "tiktok": (
            "Guion: plano de una fachada/techo y un recibo. 'Antes de comprar paneles, "
            "haga esto: mire su planilla de luz. El consumo real decide el sistema.' "
            "Cierre: 'En SunSmart revisamos su caso sin compromiso.'"
        ),
    },
    {
        "clave": "dia2-que-es-fotovoltaico",
        "media_hint": "Foto de paneles, inversor y estructura.",
        "facebook": (
            "Un sistema fotovoltaico no son solo paneles: incluye estructura, "
            "inversor, cableado y, según el caso, baterías. Cada parte tiene una "
            "función y debe dimensionarse. En SunSmart instalamos el sistema completo "
            "y revisamos las condiciones del sitio antes de proponerle algo."
        ),
        "instagram": (
            "Sistema fotovoltaico = paneles + estructura + inversor + cableado"
            " (+ baterías si el caso lo pide). No es solo poner paneles en el techo.\n\n"
            "#SunSmart #SistemasFotovoltaicos #InstalacionSolar #Guayaquil"
        ),
        "x": (
            "Un sistema fotovoltaico no es solo paneles: también estructura, inversor, "
            "cableado y baterías según el caso. Se diseña como un conjunto. #SunSmart"
        ),
        "tiktok": (
            "Guion: 'Un sistema fotovoltaico no es solo paneles.' Muestra en pantalla "
            "paneles, estructura, inversor y cableado. 'Si le venden solo los paneles, "
            "pregunte por todo lo demás.'"
        ),
    },
    {
        "clave": "dia3-hibrido",
        "media_hint": "Foto de una instalación híbrida conectada a la red.",
        "facebook": (
            "Muchos clientes empiezan buscando bajar su factura y después quieren "
            "ampliar su sistema. Un sistema híbrido le permite generar su propia "
            "energía, seguir conectado a la red y crecer por etapas. Si quiere, "
            "revisamos cómo sería su caso."
        ),
        "instagram": (
            "No tiene que pasar de cero a todo de una vez. Un sistema híbrido le "
            "permite empezar, seguir conectado a la red y ampliar cuando quiera.\n\n"
            "#SunSmart #SistemaHibrido #EnergiaSolar #Guayaquil"
        ),
        "x": (
            "Puede empezar con un sistema fotovoltaico y ampliarlo por etapas. "
            "El híbrido le deja seguir conectado a la red mientras genera su propia "
            "energía. #SunSmart #EnergiaSolar"
        ),
        "tiktok": (
            "Guion: '¿Se queda corto el sistema?' explique que se puede empezar y "
            "ampliar. 'No tiene que decidir todo hoy: se puede crecer por etapas.'"
        ),
    },
    {
        "clave": "dia4-instalacion",
        "media_hint": "Antes y después de una instalación (20 paneles).",
        "facebook": (
            "Así se ve una instalación terminada: estructura revisada, paneles "
            "nivelados y cableado ordenado. La seguridad y el orden también son parte "
            "de un buen sistema fotovoltaico. ¿Quiere ver cómo se vería en su "
            "techo o negocio?"
        ),
        "instagram": (
            "Antes y después de una instalación: estructura, paneles y cableado en su "
            "lugar. Un sistema seguro se nota desde que lo miras.\n\n"
            "#SunSmart #InstalacionSolar #PanelesSolares #Guayaquil"
        ),
        "x": (
            "Una instalación terminada se ve ordenada: estructura, paneles y cableado "
            "bien puestos. La seguridad importa tanto como el equipo. #SunSmart"
        ),
        "tiktok": (
            "Guion: transición antes/después de la instalación terminada. Texto en "
            "pantalla: 'Así queda una instalación de 20 paneles.' Cierre: '¿Quiere "
            "ver cómo se vería en su casa?'"
        ),
    },
    {
        "clave": "dia5-visita-tecnica",
        "media_hint": "Foto de una visita: techo, espacio, conexión eléctrica.",
        "facebook": (
            "Antes de cotizar, una visita técnica revisa los requerimientos del sitio: "
            "espacio disponible, estructura, punto de conexión y condiciones de "
            "instalación. Con esos datos y su consumo, podemos dimensionar el sistema "
            "con criterio y no a ojo."
        ),
        "instagram": (
            "La visita técnica no es solo 'ver el techo'. Revisamos espacio, "
            "estructura, punto de conexión y condiciones de instalación.\n\n"
            "#SunSmart #VisitaTecnica #EnergiaSolar #Guayaquil"
        ),
        "x": (
            "La visita técnica revisa espacio, estructura, punto de conexión y "
            "condiciones de instalación. Con eso y su consumo se dimensiona el sistema."
        ),
        "tiktok": (
            "Guion: 'La visita técnica no es solo mirar el techo.' Enumera: espacio, "
            "estructura, conexión, condiciones. 'Con eso le decimos qué sistema le "
            "sirve de verdad.'"
        ),
    },
    {
        "clave": "dia6-comunidad-tecnicos",
        "media_hint": "Foto de un equipo técnico trabajando en una instalación.",
        "facebook": (
            "Creemos que compartir conocimiento eleva el nivel de la instalación solar "
            "en Guayaquil. Por eso también hablamos con técnicos e instaladores: "
            "buenas prácticas, seguridad y criterios de instalación. Si es técnico y "
            "quiere intercambiar experiencias, escríbanos."
        ),
        "instagram": (
            "Aprender y enseñar también es parte del trabajo. Un espacio para hablar "
            "de instalación solar, seguridad y buenas prácticas con técnicos de "
            "Guayaquil.\n\n#SunSmart #TecnicosSolares #InstalacionSolar"
        ),
        "x": (
            "La instalación solar mejora cuando se comparte el conocimiento. Espacio "
            "para técnicos e instaladores: buenas prácticas y seguridad. #SunSmart"
        ),
        "tiktok": (
            "Guion: 'A los técnicos también les hablamos claro.' Tres consejos rápidos "
            "de seguridad en instalación solar. Invitación a comentar su experiencia."
        ),
    },
    {
        "clave": "dia7-empresas",
        "media_hint": "Foto de un sistema en un negocio, bodega o institución.",
        "facebook": (
            "Para negocios, instituciones educativas y entidades públicas, la "
            "continuidad energética es parte de la operación. Un sistema fotovoltaico "
            "puede ayudar a reducir el consumo que se compra a la red. Revisamos su "
            "caso y le decimos qué alternativa tiene sentido según su consumo y su "
            "espacio."
        ),
        "instagram": (
            "Negocios, instituciones y entidades: la energía también es parte de la "
            "operación. Revisamos su consumo y proponemos un sistema fotovoltaico "
            "según su caso.\n\n#SunSmart #EnergiaSolar #Empresas #Guayaquil"
        ),
        "x": (
            "Para negocios e instituciones, el ahorro energético no es un lujo: es "
            "parte de la operación. Revisamos consumo y espacio antes de proponer un "
            "sistema. #SunSmart"
        ),
        "tiktok": (
            "Guion: 'Si tienes un negocio, esto también te aplica.' Explica que el "
            "consumo y el espacio deciden el sistema. Cierre: 'Escríbenos y lo "
            "revisamos contigo.'"
        ),
    },
]


def _telefono_publico() -> str | None:
    # Mientras no exista un número real de atención, el borrador no publica
    # un teléfono; el CTA es "escríbenos". Se puede configurar más adelante.
    return getattr(settings, "public_whatsapp_number", None)


def _siguiente_fecha(dias: int):
    base = ahora_ecuador() + timedelta(days=dias)
    return base.replace(hour=10, minute=0, second=0, microsecond=0)


def sembrar_borradores(db: Client) -> dict:
    """Crea 7 días x 4 plataformas de borradores, sin duplicar los existentes."""
    creados = 0
    existentes = 0

    for indice, idea in enumerate(IDEAS):
        fecha = _siguiente_fecha(indice + 1)
        for plataforma in PLATAFORMAS:
            clave = f"{idea['clave']}-{plataforma}"
            ya = (
                db.table("marketing_posts")
                .select("id")
                .eq("content_key", clave)
                .limit(1)
                .execute()
            )
            if ya.data:
                existentes += 1
                continue

            db.table("marketing_posts").insert(
                {
                    "platform": plataforma,
                    "content": idea[plataforma],
                    "media_hint": idea["media_hint"],
                    "headline": HEADLINES.get(idea["clave"]),
                    "scheduled_at": fecha.isoformat(),
                    "status": "pendiente_aprobacion",
                    "content_key": clave,
                }
            ).execute()
            creados += 1

    logger.info("Director: %s borradores nuevos, %s ya existían", creados, existentes)
    return {"creados": creados, "existentes": existentes}


def resumen_para_jose(db: Client) -> str:
    pendientes = (
        db.table("marketing_posts")
        .select("id")
        .eq("status", "pendiente_aprobacion")
        .execute()
    )
    cantidad = len(pendientes.data or [])
    return (
        f"Director SunSmart: hay {cantidad} borradores de contenido pendientes de "
        "su aprobación (Facebook, Instagram, X y TikTok). Revíselos en el panel "
        "de marketing y apruebe o rechace."
    )


def avisar_a_jose(db: Client) -> bool:
    """Deja en la cola un resumen para José, como un mensaje de WhatsApp."""
    telefono = normalizar_telefono(settings.jose_phone) or settings.jose_phone
    if not telefono:
        return False
    cuerpo = resumen_para_jose(db)
    encolar(db, telefono, cuerpo, forzar=True)
    return True

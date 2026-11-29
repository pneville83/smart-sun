"""Reloj del proyecto: hora de Ecuador y horarios de silencio.

El servidor corre en UTC. Todo lo que el cliente ve —saludos, horarios de
envío— debe estar en hora de Ecuador (UTC-5, sin horario de verano).

El horario de silencio se configura por entorno, no en el código: cambiarlo
no debe requerir un despliegue.
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.config import settings

try:
    ZONA_ECUADOR = ZoneInfo("America/Guayaquil")
except Exception:  # noqa: BLE001
    # Windows sin base IANA: el desfase fijo es exacto, Ecuador no tiene DST.
    ZONA_ECUADOR = timezone(timedelta(hours=-5))


def ahora_ecuador() -> datetime:
    return datetime.now(ZONA_ECUADOR)


def es_hora_permitida(ahora: datetime | None = None) -> bool:
    """¿Es una hora razonable para escribirle a un desconocido?

    Se lee de la configuración en cada llamada, así un cambio en el .env
    (o en Render) aplica sin tocar código.
    """
    if not settings.quiet_hours_enabled:
        return True

    inicio = settings.quiet_hours_start
    fin = settings.quiet_hours_end
    momento = ahora or ahora_ecuador()

    # Inicio igual a fin: no hay ventana de silencio.
    if inicio == fin:
        return True

    # Ventana normal (8→20) o que cruza medianoche (22→6).
    if inicio < fin:
        return inicio <= momento.hour < fin
    return momento.hour >= inicio or momento.hour < fin

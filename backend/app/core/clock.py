"""Reloj del proyecto: hora de Ecuador y horarios de silencio.

El servidor corre en UTC. Todo lo que el cliente ve —saludos, horarios de
envío— debe estar en hora de Ecuador (UTC-5, sin horario de verano).
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

try:
    ZONA_ECUADOR = ZoneInfo("America/Guayaquil")
except Exception:  # noqa: BLE001
    # Windows sin base IANA: el desfase fijo es exacto, Ecuador no tiene DST.
    ZONA_ECUADOR = timezone(timedelta(hours=-5))

# Fuera de este rango no se escriben mensajes comerciales.
HORA_INICIO = 8
HORA_FIN = 20


def ahora_ecuador() -> datetime:
    return datetime.now(ZONA_ECUADOR)


def es_hora_permitida(
    ahora: datetime | None = None,
    inicio: int = HORA_INICIO,
    fin: int = HORA_FIN,
) -> bool:
    """¿Es una hora razonable para escribirle a un desconocido?"""
    momento = ahora or ahora_ecuador()
    return inicio <= momento.hour < fin

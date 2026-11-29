"""Endpoints del buzón de salida. Los usa el puente, no el panel.

El puente pregunta cada pocos segundos: "¿hay algo para enviar?".
Así el TV Box no necesita IP pública ni el backend sabe enviar WhatsApp.
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel
from supabase import Client

from app.config import settings
from app.core.clock import es_hora_permitida
from app.db import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/outbox", tags=["outbox"])


def requerir_puente(x_webhook_secret: str = Header(default="")) -> None:
    """Solo el puente (que conoce el secreto) puede leer y confirmar la cola."""
    import hmac

    if not settings.webhook_secret:
        raise HTTPException(500, "WEBHOOK_SECRET no configurado")
    if not hmac.compare_digest(x_webhook_secret, settings.webhook_secret):
        raise HTTPException(401, "Firma inválida")


class Confirmacion(BaseModel):
    ids: list[str]
    ok: bool
    error: str | None = None


@router.get("/pendientes", dependencies=[Depends(requerir_puente)])
def pendientes(
    limite: int = Query(default=5, ge=1, le=20),
    db: Client | None = Depends(get_db),
) -> dict:
    if db is None:
        raise HTTPException(503, "Base de datos no configurada")

    respuesta = (
        db.table("outbox")
        .select("id,phone,body,forzar")
        .eq("status", "pendiente")
        .order("created_at")
        .limit(limite)
        .execute()
    )
    filas = respuesta.data or []

    # Horario de silencio: de noche no se escribe a desconocidos.
    # Lo marcado como "forzar" (pruebas de José) sí sale.
    if not es_hora_permitida():
        filas = [f for f in filas if f.get("forzar")]
        if not filas:
            return {"items": [], "motivo": "fuera_de_horario"}

    filas = filas[:limite]

    # Se marcan antes de entregarlas: si el puente se cae a mitad, el
    # mensaje no se reenvía dos veces (el riesgo de duplicar es peor
    # que el de reintentar).
    for fila in filas:
        db.table("outbox").update({"status": "enviando"}).eq("id", fila["id"]).execute()

    return {"items": filas}


@router.post("/confirmar", dependencies=[Depends(requerir_puente)])
def confirmar(datos: Confirmacion, db: Client | None = Depends(get_db)) -> dict:
    if db is None:
        raise HTTPException(503, "Base de datos no configurada")

    if datos.ok:
        cambio = {
            "status": "enviado",
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
    else:
        cambio = {"status": "error", "last_error": (datos.error or "sin detalle")[:300]}

    for identificador in datos.ids:
        db.table("outbox").update(cambio).eq("id", identificador).execute()

    return {"actualizados": len(datos.ids)}

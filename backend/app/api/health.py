"""SunSmart · endpoint de salud.

Es lo primero que construimos y lo último que dejamos de mirar.
UptimeRobot lo consulta cada 5 minutos: si no responde 200, alguien se entera.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response
from supabase import Client

from app.config import settings
from app.db import get_db

router = APIRouter(tags=["sistema"])

# Tabla mínima que debe existir para considerar la base "viva".
_HEALTH_TABLE = "leads"


@router.api_route("/health", methods=["GET", "HEAD"])
def health(response: Response, db: Client | None = Depends(get_db)) -> dict:
    checks: dict[str, str] = {}
    detail: str | None = None
    # Ojo: el `Response` que inyecta FastAPI llega con status_code = None.
    # No sirve para deducir el estado; el estado se lleva en esta variable.
    healthy = True

    if db is None:
        healthy = False
        checks["db"] = "sin configurar"
        detail = "Faltan SUPABASE_URL o SUPABASE_SERVICE_KEY"
    else:
        try:
            # Consulta barata: solo comprueba que la base responde y la tabla existe.
            db.table(_HEALTH_TABLE).select("id").limit(1).execute()
            checks["db"] = "ok"
        except Exception as exc:  # noqa: BLE001 - aquí queremos ver cualquier fallo
            healthy = False
            checks["db"] = "error"
            # El mensaje ayuda a diagnosticar; nunca incluye la clave.
            detail = f"{type(exc).__name__}: {str(exc)[:200]}"

    if not healthy:
        response.status_code = 503

    payload = {
        "status": "ok" if healthy else "degraded",
        "version": settings.app_version,
        "env": settings.app_env,
        "checks": checks,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if detail:
        payload["detail"] = detail
    return payload

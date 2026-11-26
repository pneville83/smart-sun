"""Dependencias compartidas de la API."""

from fastapi import Cookie, HTTPException, status

from app.config import settings
from app.core.security import verify_session_token

COOKIE_NAME = "session"


def require_session(session: str | None = Cookie(default=None)) -> None:
    """Puerta de entrada a las rutas del panel.

    Si no hay cookie válida, 401. Si el servidor no tiene SESSION_SECRET
    configurado, 500: preferimos fallar a dejar el panel abierto.
    """
    if not settings.session_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SESSION_SECRET no configurado",
        )
    if not session or not verify_session_token(session, settings.session_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No autenticado",
        )

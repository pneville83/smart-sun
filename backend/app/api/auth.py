"""Autenticación del panel: una sola persona, una sola contraseña.

Decisiones:
- La contraseña se guarda como huella (PBKDF2), nunca en claro.
- La sesión va en una cookie httpOnly: JavaScript del navegador NO puede
  leerla, así que un XSS no puede robarla. Por eso no usamos localStorage.
- El token va firmado y caduca a los 7 días.
"""

from fastapi import APIRouter, Cookie, HTTPException, Response, status
from pydantic import BaseModel

from app.api.deps import COOKIE_NAME
from app.config import settings
from app.core.security import create_session_token, verify_password, verify_session_token

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_TTL_SECONDS = 7 * 24 * 3600


class LoginIn(BaseModel):
    password: str


@router.post("/login")
def login(datos: LoginIn, response: Response) -> dict:
    if not settings.panel_password_hash or not settings.session_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Panel sin configurar: faltan PANEL_PASSWORD_HASH o SESSION_SECRET",
        )

    if not verify_password(datos.password, settings.panel_password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Contraseña incorrecta",
        )

    token = create_session_token(settings.session_secret, SESSION_TTL_SECONDS)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=settings.is_production,  # en local no hay HTTPS
        samesite="lax",
        path="/",
    )
    return {"authenticated": True}


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"authenticated": False}


@router.get("/me")
def me(session: str | None = Cookie(default=None)) -> dict:
    """Para que el panel sepa si mostrar el login o la lista."""
    valido = bool(
        settings.session_secret
        and session
        and verify_session_token(session, settings.session_secret)
    )
    return {"authenticated": valido}

"""SunSmart · API backend.

Punto de entrada. Aquí se monta la aplicación, se configuran CORS y cabeceras de
seguridad, y se registran los routers. Nada de lógica de negocio: eso vive en
`api/`, `services/` y `models/`.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.leads import router as leads_router
from app.api.marketing import router as marketing_router
from app.api.outbox import router as outbox_router
from app.api.webhooks import router as webhooks_router
from app.config import settings

# Sin esto, los logger.info() de la aplicación no se ven: uvicorn configura
# el logging y deja los loggers propios en nivel WARNING.
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(levelname)s %(name)s: %(message)s",
)

app = FastAPI(
    title="SunSmart API",
    version=settings.app_version,
    # La documentación interactiva se apaga en producción: menos superficie expuesta.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Cabeceras mínimas de seguridad en todas las respuestas.

    No sustituyen a una revisión seria, pero cuestan cero y cierran las puertas
    más obvias (sniffing de tipos, clickjacking, fugas de referrer).
    """
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(leads_router)
app.include_router(marketing_router)
app.include_router(outbox_router)
app.include_router(webhooks_router)

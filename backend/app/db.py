"""Smart Sun · acceso a Supabase.

Un solo cliente, creado una vez y reutilizado. Si faltan credenciales, se lanza
un error explícito en vez de dejar que el sistema "funcione" a medias.
"""

from functools import lru_cache

from supabase import Client, create_client

from app.config import settings


class DatabaseNotConfigured(RuntimeError):
    """Faltan SUPABASE_URL o SUPABASE_SERVICE_KEY en el entorno."""


@lru_cache(maxsize=1)
def get_client() -> Client:
    # Limpieza defensiva: los errores de copiar/pegar son la causa número uno
    # de "APIError" sin explicación.
    url = (settings.supabase_url or "").strip().rstrip("/")
    key = (settings.supabase_service_key or "").strip()

    # El dashboard muestra dos URLs: la "API URL" termina en /rest/v1 y el
    # cliente ya añade esa ruta. Si viene pegada, se quita (error PGRST125).
    if url.endswith("/rest/v1"):
        url = url[: -len("/rest/v1")]

    if not url or not key:
        raise DatabaseNotConfigured(
            "Faltan SUPABASE_URL o SUPABASE_SERVICE_KEY. Revisa tu .env."
        )
    return create_client(url, key)


def get_db() -> Client | None:
    """Dependencia de FastAPI: devuelve el cliente o None si no está configurado.

    No lanza excepción porque /health necesita *reportar* el problema, no reventar.
    """
    try:
        return get_client()
    except DatabaseNotConfigured:
        return None

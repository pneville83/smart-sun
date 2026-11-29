"""Smart Sun · configuración.

Todo lo que el sistema necesita del entorno, en un solo lugar y tipado.
Si falta una clave, el sistema NO adivina: falla con un mensaje claro (o reporta
"degradado" en /health, según el caso).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Aplicación
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    # CORS: orígenes permitidos, separados por coma
    cors_origins: str = "http://localhost:5173"

    # Supabase (la service key vive SOLO aquí, en el backend)
    supabase_url: str = ""
    supabase_service_key: str = ""

    # Seguridad
    webhook_secret: str = ""
    session_secret: str = ""
    # Huella de la contraseña del panel (nunca la contraseña en claro).
    # Se genera con: python -m app.core.security "mi-contraseña"
    panel_password_hash: str = ""

    # Modelos de IA
    deepseek_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ai_monthly_budget_usd: float = 5.0

    # Número de José. Solo él puede dar órdenes al agente por WhatsApp.
    # Acepta cualquier formato; se normaliza al usarlo.
    jose_phone: str = ""

    # Horario de silencio: fuera de este rango no salen mensajes comerciales.
    # Se puede desactivar (útil en pruebas), pero en producción debe estar activo.
    quiet_hours_enabled: bool = True
    quiet_hours_start: int = 8
    quiet_hours_end: int = 20

    # Google Calendar
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = ""

    model_config = SettingsConfigDict(
        # Busca .env en el directorio actual y, si no, un nivel arriba (raíz del repo).
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

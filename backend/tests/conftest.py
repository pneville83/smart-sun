"""Aislamiento: las pruebas nunca deben tocar servicios reales.

Sin esto, un `.env` con claves válidas hace que los tests llamen a DeepSeek
de verdad: lentos, caros y con resultados distintos en cada ejecución.
"""

import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def _entorno_aislado(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    monkeypatch.setattr(settings, "vision_api_key", "")
    monkeypatch.setattr(settings, "jose_phone", "")
    monkeypatch.setattr(settings, "webhook_secret", "")
    yield

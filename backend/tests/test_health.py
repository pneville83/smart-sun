"""Pruebas del esqueleto: lo mínimo que debe funcionar siempre.

No prueban lógica de negocio (todavía no hay). Prueban que el sistema arranque,
que responda y que **falle de forma visible** cuando la base no está.
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app

client = TestClient(app)


class FakeQuery:
    """Imita la cadena .table().select().limit().execute() de Supabase."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def select(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        if self.fail:
            raise RuntimeError("base caída")
        return SimpleNamespace(data=[])


class FakeClient:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self.fail)


@pytest.fixture(autouse=True)
def _limpiar_overrides():
    yield
    app.dependency_overrides.clear()


def test_health_ok():
    app.dependency_overrides[get_db] = lambda: FakeClient()
    r = client.get("/health")

    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["checks"]["db"] == "ok"
    assert body["version"] == "0.1.0"


def test_health_base_caida_responde_503():
    app.dependency_overrides[get_db] = lambda: FakeClient(fail=True)
    r = client.get("/health")

    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "degraded"
    assert body["checks"]["db"] == "error"
    assert body["detail"].startswith("RuntimeError")


def test_health_sin_configurar_responde_503():
    app.dependency_overrides[get_db] = lambda: None
    r = client.get("/health")

    assert r.status_code == 503
    assert r.json()["checks"]["db"] == "sin configurar"


def test_cabeceras_de_seguridad():
    app.dependency_overrides[get_db] = lambda: FakeClient()
    r = client.get("/health")

    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer"

def test_health_acepta_head():
    """UptimeRobot usa HEAD: debe dar 200, no 405."""
    app.dependency_overrides[get_db] = lambda: FakeClient()
    r = client.head("/health")
    assert r.status_code == 200

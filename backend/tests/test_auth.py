"""Pruebas de autenticación: la puerta del panel."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import COOKIE_NAME
from app.config import settings
from app.core.security import hash_password
from app.db import get_db
from app.main import app

# Se calcula una vez: PBKDF2 es lento a propósito.
HUELLA = hash_password("clave-secreta")


class FakeQuery:
    def select(self, *args, **kwargs):
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        return SimpleNamespace(data=[])


class FakeDB:
    def table(self, name):
        return FakeQuery()


@pytest.fixture(autouse=True)
def _configuracion(monkeypatch):
    monkeypatch.setattr(settings, "panel_password_hash", HUELLA)
    monkeypatch.setattr(settings, "session_secret", "x" * 64)
    app.dependency_overrides[get_db] = lambda: FakeDB()
    yield
    app.dependency_overrides.clear()


def test_login_correcto_entrega_cookie():
    with TestClient(app) as cliente:
        r = cliente.post("/api/auth/login", json={"password": "clave-secreta"})

    assert r.status_code == 200
    assert r.json()["authenticated"] is True
    assert COOKIE_NAME in r.cookies


def test_login_incorrecto():
    with TestClient(app) as cliente:
        r = cliente.post("/api/auth/login", json={"password": "no-es-esa"})

    assert r.status_code == 401


def test_leads_sin_sesion_da_401():
    with TestClient(app) as cliente:
        r = cliente.get("/api/leads")

    assert r.status_code == 401


def test_leads_con_sesion_devuelve_lista():
    with TestClient(app) as cliente:
        cliente.post("/api/auth/login", json={"password": "clave-secreta"})
        r = cliente.get("/api/leads")

    assert r.status_code == 200
    assert r.json() == {"items": []}


def test_me_refleja_el_estado_de_la_sesion():
    with TestClient(app) as cliente:
        assert cliente.get("/api/auth/me").json()["authenticated"] is False
        cliente.post("/api/auth/login", json={"password": "clave-secreta"})
        assert cliente.get("/api/auth/me").json()["authenticated"] is True


def test_logout_cierra_la_sesion():
    with TestClient(app) as cliente:
        cliente.post("/api/auth/login", json={"password": "clave-secreta"})
        cliente.post("/api/auth/logout")
        assert cliente.get("/api/auth/me").json()["authenticated"] is False


def test_panel_sin_configurar_no_abre():
    """Si falta el hash o el secreto, el login falla cerrado (500), no abierto."""
    settings.panel_password_hash = ""
    with TestClient(app) as cliente:
        r = cliente.post("/api/auth/login", json={"password": "lo-que-sea"})

    assert r.status_code == 500

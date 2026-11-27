"""Pruebas del webhook: la puerta que da al mundo exterior."""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

SECRETO = "secreto-de-prueba"

CUERPO = {
    "from": "+593990000000",
    "text": "hola",
    "name": "Cliente",
    "message_id": "ABC123",
}


@pytest.fixture(autouse=True)
def _secreto(monkeypatch):
    monkeypatch.setattr(settings, "webhook_secret", SECRETO)
    yield


def test_sin_secreto_configurado_falla_cerrado(monkeypatch):
    monkeypatch.setattr(settings, "webhook_secret", "")
    with TestClient(app) as cliente:
        r = cliente.post("/api/webhooks/whatsapp", json=CUERPO)

    assert r.status_code == 500


def test_sin_cabecera_da_401():
    with TestClient(app) as cliente:
        r = cliente.post("/api/webhooks/whatsapp", json=CUERPO)

    assert r.status_code == 401


def test_con_secreto_invalido_da_401():
    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp", json=CUERPO, headers={"X-Webhook-Secret": "otro"}
        )

    assert r.status_code == 401


def test_con_secreto_correcto_responde():
    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json=CUERPO,
            headers={"X-Webhook-Secret": SECRETO},
        )

    assert r.status_code == 200
    assert r.json()["reply"] == "Recibido: hola"


def test_el_campo_from_se_mapea_bien():
    """El puente manda 'from', que es palabra reservada en Python."""
    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json={"from": "+593991111111", "text": "prueba"},
            headers={"X-Webhook-Secret": SECRETO},
        )

    assert r.status_code == 200

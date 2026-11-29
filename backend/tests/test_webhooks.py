"""Pruebas del webhook: la puerta que da al mundo exterior."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_db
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
    assert r.json()["reply"].startswith("Gracias por escribir")


def test_el_campo_from_se_mapea_bien():
    """El puente manda 'from', que es palabra reservada en Python."""
    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json={"from": "+593991111111", "text": "prueba"},
            headers={"X-Webhook-Secret": SECRETO},
        )

    assert r.status_code == 200

# --- Guardado de la conversación ---------------------------------

class FakeQuery:
    """Registra los insert para poder afirmar qué se guardó."""

    def __init__(self, tabla: str, registro: list, existente: bool):
        self.tabla = tabla
        self.registro = registro
        self.existente = existente
        self._insert = None

    def select(self, *a, **k):
        return self

    def eq(self, *a, **k):
        return self

    def limit(self, *a, **k):
        return self

    def order(self, *a, **k):
        return self

    def gte(self, *a, **k):
        return self

    def update(self, *a, **k):
        return self

    def insert(self, datos):
        self._insert = datos
        return self

    def execute(self):
        if self._insert is not None:
            self.registro.append((self.tabla, self._insert))
            return SimpleNamespace(data=[{"id": "lead-1"}])
        return SimpleNamespace(data=[{"id": "lead-1"}] if self.existente else [])


class FakeDB:
    def __init__(self, existente: bool = False):
        self.registro: list = []
        self.existente = existente

    def table(self, nombre: str) -> FakeQuery:
        return FakeQuery(nombre, self.registro, self.existente)


def test_guarda_mensaje_entrante_y_saliente():
    db = FakeDB()
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json=CUERPO,
            headers={"X-Webhook-Secret": SECRETO},
        )

    app.dependency_overrides.clear()

    assert r.status_code == 200
    enviados = [d for tabla, d in db.registro if tabla == "messages"]
    assert len(enviados) == 2
    assert enviados[0]["direction"] == "in"
    assert enviados[0]["external_id"] == "ABC123"
    assert enviados[1]["direction"] == "out"


def test_no_duplica_lead_si_el_telefono_ya_existe():
    db = FakeDB(existente=True)
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as cliente:
        cliente.post(
            "/api/webhooks/whatsapp",
            json=CUERPO,
            headers={"X-Webhook-Secret": SECRETO},
        )

    app.dependency_overrides.clear()

    assert not [t for t, _ in db.registro if t == "leads"], "no debe crear otro lead"


def test_la_base_caida_no_rompe_la_respuesta():
    """Registrar es importante; responder al cliente, más."""

    class DBQueFalla:
        def table(self, nombre):
            raise RuntimeError("base caída")

    app.dependency_overrides[get_db] = lambda: DBQueFalla()

    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json=CUERPO,
            headers={"X-Webhook-Secret": SECRETO},
        )

    app.dependency_overrides.clear()

    assert r.status_code == 200
    assert r.json()["reply"].startswith("Gracias por escribir")

def test_el_dueno_agrega_un_contacto(monkeypatch):
    monkeypatch.setattr(settings, "jose_phone", "0984065200")
    db = FakeDB()
    app.dependency_overrides[get_db] = lambda: db

    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json={"from": "+593984065200", "text": "agenda a 0999999999"},
            headers={"X-Webhook-Secret": SECRETO},
        )

    app.dependency_overrides.clear()

    assert r.json()["reply"].startswith("Listo, José.")
    creados = [d for tabla, d in db.registro if tabla == "leads"]
    assert creados and creados[0]["source"] == "jose"


def test_el_dueno_se_reconoce_en_cualquier_formato(monkeypatch):
    monkeypatch.setattr(settings, "jose_phone", "+593 98 406 5200")
    app.dependency_overrides[get_db] = lambda: FakeDB()

    with TestClient(app) as cliente:
        r = cliente.post(
            "/api/webhooks/whatsapp",
            json={"from": "593984065200", "text": "hola"},
            headers={"X-Webhook-Secret": SECRETO},
        )

    app.dependency_overrides.clear()
    assert "No encontré un número" in r.json()["reply"]

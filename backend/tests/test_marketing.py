"""Pruebas del Director: borradores idempotentes y aviso a José."""

from app.config import settings
from app.services import marketing


class FakeQuery:
    def __init__(self, tabla, filas):
        self.tabla = tabla
        self.filas = filas
        self._insert = None
        self._eq = None

    def select(self, *a, **k):
        return self

    def eq(self, columna, valor):
        self._eq = (columna, valor)
        return self

    def limit(self, *a, **k):
        return self

    def insert(self, datos):
        self._insert = datos
        return self

    def execute(self):
        if self._insert is not None:
            self.filas.append(dict(self._insert))
            return type("R", (), {"data": [dict(self._insert)]})()
        if self._eq:
            col, val = self._eq
            return type("R", (), {"data": [f for f in self.filas if f.get(col) == val]})()
        return type("R", (), {"data": list(self.filas)})()


class FakeDB:
    def __init__(self):
        self.tablas = {"marketing_posts": []}

    def table(self, nombre):
        self.tablas.setdefault(nombre, [])
        return FakeQuery(nombre, self.tablas[nombre])


def test_sembrar_crea_7_ideas_por_4_plataformas():
    db = FakeDB()
    resultado = marketing.sembrar_borradores(db)
    assert resultado["creados"] == 28
    assert resultado["existentes"] == 0
    assert len(db.tablas["marketing_posts"]) == 28


def test_sembrar_es_idempotente():
    db = FakeDB()
    marketing.sembrar_borradores(db)
    resultado = marketing.sembrar_borradores(db)
    assert resultado["creados"] == 0
    assert resultado["existentes"] == 28
    assert len(db.tablas["marketing_posts"]) == 28


def test_avisar_a_jose_encola_un_resumen(monkeypatch):
    db = FakeDB()
    marketing.sembrar_borradores(db)
    monkeypatch.setattr(settings, "jose_phone", "0984065200")
    capturado = {}

    def falso_encolar(base, telefono, cuerpo, lead_id=None, forzar=False):
        capturado.update(telefono=telefono, cuerpo=cuerpo)
        return "id-1"

    monkeypatch.setattr(marketing, "encolar", falso_encolar)

    assert marketing.avisar_a_jose(db) is True
    assert capturado["telefono"] == "+593984065200"
    assert "28 borradores" in capturado["cuerpo"]

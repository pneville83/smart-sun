"""Pruebas del horario de silencio y del forzado de pruebas."""

from datetime import datetime, timezone

import pytest

from app.core.clock import es_hora_permitida
from app.services.owner_commands import interpretar


@pytest.mark.parametrize(
    ("hora", "permitida"),
    [(7, False), (8, True), (12, True), (19, True), (20, False), (2, False)],
)
def test_horario_de_silencio(hora, permitida):
    momento = datetime(2026, 11, 29, hora, 0, tzinfo=timezone.utc)
    assert es_hora_permitida(momento) is permitida


@pytest.mark.parametrize("texto", ["agenda ahora a 0984065200", "prueba a 0984065200", "urgente 0984065200"])
def test_palabras_que_saltan_el_horario(texto):
    assert interpretar(texto)["forzar"] is True


def test_orden_normal_no_fuerza():
    assert interpretar("agenda a 0984065200")["forzar"] is False


def test_el_horario_se_configura_por_entorno(monkeypatch):
    from app.config import settings

    momento = datetime(2026, 11, 29, 7, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(settings, "quiet_hours_enabled", False)
    assert es_hora_permitida(momento) is True

    monkeypatch.setattr(settings, "quiet_hours_enabled", True)
    monkeypatch.setattr(settings, "quiet_hours_start", 6)
    assert es_hora_permitida(momento) is True

    monkeypatch.setattr(settings, "quiet_hours_start", 9)
    assert es_hora_permitida(momento) is False


def test_ventana_que_cruza_medianoche(monkeypatch):
    """22 a 6: permitido de noche, bloqueado de día."""
    from app.config import settings

    monkeypatch.setattr(settings, "quiet_hours_enabled", True)
    monkeypatch.setattr(settings, "quiet_hours_start", 22)
    monkeypatch.setattr(settings, "quiet_hours_end", 6)

    assert es_hora_permitida(datetime(2026, 11, 29, 23, 0, tzinfo=timezone.utc)) is True
    assert es_hora_permitida(datetime(2026, 11, 29, 3, 0, tzinfo=timezone.utc)) is True
    assert es_hora_permitida(datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)) is False

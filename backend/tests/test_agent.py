"""Pruebas del agente: que responda, y que falle con dignidad."""

import pytest

from app.config import settings
from app.services import agent


def test_sin_api_key_devuelve_respaldo(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    assert agent.responder([], "hola") == agent.RESPUESTA_POR_PASO["pedir_planilla"]


def test_responde_con_el_texto_del_modelo(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "clave-falsa")
    monkeypatch.setattr(agent, "_llamar_modelo", lambda mensajes, json_mode=False: "Claro, ¿el martes le viene bien?")

    assert agent.responder([], "quiero una visita") == "Claro, ¿el martes le viene bien?"


def test_el_historial_llega_al_modelo(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "clave-falsa")
    capturado = {}

    def falso(mensajes, json_mode=False):
        capturado["mensajes"] = mensajes
        return "ok"

    monkeypatch.setattr(agent, "_llamar_modelo", falso)

    historial = [
        {"role": "user", "content": "buenas"},
        {"role": "assistant", "content": "buenas tardes, ¿en qué le ayudo?"},
    ]
    agent.responder(historial, "quiero paneles")

    mensajes = capturado["mensajes"]
    assert mensajes[0]["role"] == "system"
    assert mensajes[-1] == {"role": "user", "content": "quiero paneles"}
    assert len(mensajes) == 4  # sistema + 2 de historial + el nuevo


def test_si_el_modelo_falla_responde_igual(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "clave-falsa")

    def revienta(_):
        raise RuntimeError("sin red")

    monkeypatch.setattr(agent, "_llamar_modelo", revienta)

    assert agent.responder([], "hola") == agent.RESPUESTA_POR_PASO["pedir_planilla"]


def test_recorta_respuestas_largas(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "clave-falsa")
    monkeypatch.setattr(agent, "_llamar_modelo", lambda _, json_mode=False: "x" * 2000)

    assert len(agent.responder([], "hola")) == agent.MAX_CARACTERES

def test_el_saludo_depende_de_la_hora_de_ecuador(monkeypatch):
    """El modelo no debe adivinar la hora: se le entrega calculada."""
    from datetime import datetime, timezone

    from app.services import agent

    monkeypatch.setattr(
        agent, "ahora_ecuador", lambda: datetime(2026, 11, 29, 21, 30, tzinfo=timezone.utc)
    )
    saludo, fecha = agent._momento_actual()
    assert saludo == "Buenas noches"
    assert "29 de noviembre de 2026" in fecha
    assert "21:30" in fecha


def test_de_madrugada_no_dice_buenos_dias(monkeypatch):
    from datetime import datetime, timezone

    from app.services import agent

    monkeypatch.setattr(
        agent, "ahora_ecuador", lambda: datetime(2026, 11, 29, 2, 15, tzinfo=timezone.utc)
    )
    assert agent._momento_actual()[0] == "Buenas noches"


def test_el_prompt_prohibe_decir_paneles_solares():
    from app.services import agent

    assert "paneles solares" in agent.SISTEMA
    assert "sistemas fotovoltaicos" in agent.SISTEMA

def test_respuesta_vacia_del_modelo_usa_respaldo(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "clave-falsa")
    monkeypatch.setattr(agent, "_llamar_modelo", lambda mensajes, json_mode=False: "   ")

    assert agent.conversar([], "hola", "pedir_direccion")[0] == agent.RESPUESTA_POR_PASO["pedir_direccion"]

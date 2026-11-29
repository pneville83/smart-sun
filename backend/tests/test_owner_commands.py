"""Pruebas de las órdenes del dueño: interpretar sin tocar nada."""

import pytest

from app.services.owner_commands import extraer_nombre, extraer_telefono, interpretar


@pytest.mark.parametrize(
    "texto",
    [
        "agenda a 0984065200",
        "nuevo lead 593984065200",
        "agrega +593 98 406 5200 por favor",
        "contacta a (098) 406-5200 mañana",
    ],
)
def test_encuentra_el_numero_en_cualquier_formato(texto):
    assert interpretar(texto)["telefono"] == "+593984065200"


def test_sin_numero_pide_el_dato():
    orden = interpretar("agrega un cliente nuevo")
    assert orden["accion"] == "pedir_numero"
    assert "teléfono" in orden["respuesta"]


def test_no_confunde_precios_con_telefonos():
    """Un mensaje con montos no debe crear un lead falso."""
    assert extraer_telefono("el proyecto cuesta 12.500 dólares") is None


def test_extrae_el_nombre_si_viene():
    assert extraer_nombre("nuevo lead 0984065200, se llama María Fernanda") == "María Fernanda"


def test_sin_nombre_devuelve_none():
    assert extraer_nombre("agenda a 0984065200") is None

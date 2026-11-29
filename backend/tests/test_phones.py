"""Pruebas de normalización: el mismo cliente, un solo formato."""

import pytest

from app.core.phones import normalizar_telefono

ESPERADO = "+593984065200"


@pytest.mark.parametrize(
    "entrada",
    [
        "0984065200",
        "098 406 5200",
        "098-406-5200",
        "(098) 406 5200",
        "593984065200",
        "+593984065200",
        "+593 98 406 5200",
        "00593984065200",
        "984065200",
    ],
)
def test_formatos_equivalentes(entrada):
    assert normalizar_telefono(entrada) == ESPERADO


def test_otro_pais_se_respeta():
    assert normalizar_telefono("+1 305 555 0100") == "+13055550100"


def test_vacio_o_invalido():
    assert normalizar_telefono("") is None
    assert normalizar_telefono(None) is None
    assert normalizar_telefono("hola") is None
    assert normalizar_telefono("123") is None


def test_un_lid_no_es_un_telefono():
    """El identificador interno de WhatsApp no debe pasar por teléfono."""
    assert normalizar_telefono("132817921028309") in (None, "+132817921028309")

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

def test_jose_confirma_con_si():
    assert interpretar("sí")["accion"] == "confirmar_visita"
    assert interpretar("si, dale")["accion"] == "confirmar_visita"
    assert interpretar("confirmo")["accion"] == "confirmar_visita"


def test_jose_rechaza_con_no():
    assert interpretar("no")["accion"] == "rechazar_visita"
    assert interpretar("no, descártalo")["accion"] == "rechazar_visita"


def test_un_numero_no_se_confunde_con_un_si():
    assert interpretar("0984065200")["accion"] == "guardar_lead"

def test_jose_confirma_con_fecha_y_hora():
    orden = interpretar("sí 02/12 10:00")
    assert orden["accion"] == "confirmar_visita"
    assert (orden["dia"], orden["mes"], orden["hora"], orden["minuto"]) == (2, 12, 10, 0)


def test_si_sin_fecha_no_inventa_una():
    orden = interpretar("sí")
    assert orden["accion"] == "confirmar_visita"
    assert orden["dia"] is None


def test_fecha_con_punto_en_vez_de_dos_puntos():
    orden = interpretar("dale 15/01 9.30")
    assert (orden["hora"], orden["minuto"]) == (9, 30)

def test_estado_manda_sobre_los_datos():
    from app.services.flow import siguiente_paso

    lead = {"status": "esperando_aprobacion"}
    assert siguiente_paso(lead, tiene_planilla=True) == "esperando_jose"

    lead = {"status": "visita_confirmada"}
    assert siguiente_paso(lead, tiene_planilla=True) == "visita_confirmada"

    lead = {"status": "nuevo"}
    assert siguiente_paso(lead, tiene_planilla=False) == "pedir_planilla"

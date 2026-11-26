"""Pruebas de las piezas criptográficas, sin pasar por HTTP."""

import time

from app.core.security import (
    create_session_token,
    hash_password,
    verify_password,
    verify_session_token,
)

SECRETO = "s" * 64


def test_la_huella_no_contiene_la_contrasena():
    huella = hash_password("hola-mundo")
    assert "hola-mundo" not in huella
    assert huella.startswith("pbkdf2_sha256$")


def test_la_misma_contrasena_da_huellas_distintas():
    """Sal aleatoria: dos usuarios con la misma clave no comparten huella."""
    assert hash_password("igual") != hash_password("igual")


def test_verificacion_de_contrasena():
    huella = hash_password("correcta")
    assert verify_password("correcta", huella) is True
    assert verify_password("incorrecta", huella) is False
    assert verify_password("correcta", "basura") is False


def test_token_valido():
    token = create_session_token(SECRETO, 60)
    assert verify_session_token(token, SECRETO) is True


def test_token_vencido():
    token = create_session_token(SECRETO, -10)
    assert verify_session_token(token, SECRETO) is False


def test_token_manipulado():
    """Alargar la fecha rompe la firma: no se puede hacer trampa."""
    expira = int(time.time()) + 999999
    assert verify_session_token(f"v1.{expira}.firmafalsa", SECRETO) is False


def test_token_con_otro_secreto():
    token = create_session_token(SECRETO, 60)
    assert verify_session_token(token, "otro-secreto") is False

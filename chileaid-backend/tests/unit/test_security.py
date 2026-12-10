import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

pytestmark = pytest.mark.unit


def test_hash_no_guarda_la_contrasena_en_claro():
    assert hash_password("secreta123") != "secreta123"


def test_verify_password_acepta_la_correcta_y_rechaza_otra():
    hashed = hash_password("secreta123")
    assert verify_password("secreta123", hashed)
    assert not verify_password("otra", hashed)


def test_token_conserva_los_claims():
    token = create_access_token({"sub": "abc", "role": "donor"})
    claims = decode_access_token(token)
    assert claims["sub"] == "abc"
    assert claims["role"] == "donor"


def test_token_manipulado_se_rechaza():
    assert decode_access_token("no-es-un-token") is None

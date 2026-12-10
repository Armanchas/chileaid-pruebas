import pytest

from app.core.security import decode_access_token
from app.models import UserRole
from app.services.auth_service import CredencialesInvalidas, iniciar_sesion

pytestmark = pytest.mark.unit


def test_donante_recibe_token_con_su_rol(db, crear_usuario):
    usuario = crear_usuario("donante@prueba.cl", "clave-1234", UserRole.DONOR)

    claims = decode_access_token(iniciar_sesion(db, "donante@prueba.cl", "clave-1234"))

    assert claims["sub"] == str(usuario.id)
    assert claims["role"] == "donor"
    assert "organization_id" not in claims


def test_administrador_recibe_token_con_rol_admin(db, crear_usuario):
    crear_usuario("admin@prueba.cl", "clave-1234", UserRole.ADMIN)

    claims = decode_access_token(iniciar_sesion(db, "admin@prueba.cl", "clave-1234"))

    assert claims["role"] == "admin"


def test_organizacion_recibe_token_con_su_organization_id(
    db, crear_usuario, crear_organizacion
):
    usuario = crear_usuario("org@prueba.cl", "clave-1234", UserRole.ORG)
    organizacion = crear_organizacion(usuario)

    claims = decode_access_token(iniciar_sesion(db, "org@prueba.cl", "clave-1234"))

    assert claims["role"] == "org"
    assert claims["organization_id"] == str(organizacion.id)


def test_organizacion_sin_registro_institucional_no_lleva_organization_id(
    db, crear_usuario
):
    crear_usuario("org@prueba.cl", "clave-1234", UserRole.ORG)

    claims = decode_access_token(iniciar_sesion(db, "org@prueba.cl", "clave-1234"))

    assert "organization_id" not in claims


def test_contrasena_incorrecta_se_rechaza(db, crear_usuario):
    crear_usuario("donante@prueba.cl", "clave-1234")

    with pytest.raises(CredencialesInvalidas):
        iniciar_sesion(db, "donante@prueba.cl", "otra-clave")


def test_email_inexistente_se_rechaza(db):
    with pytest.raises(CredencialesInvalidas):
        iniciar_sesion(db, "noexiste@prueba.cl", "clave-1234")

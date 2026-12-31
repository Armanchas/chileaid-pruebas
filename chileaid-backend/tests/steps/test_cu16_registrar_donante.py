import pytest
from pytest_bdd import given, scenarios, then, when
from sqlalchemy import select

from app.core.security import decode_access_token, verify_password
from app.models import User, UserRole

pytestmark = pytest.mark.integracion
scenarios("../features/cu16_registrar_donante.feature")


@given("un visitante con datos válidos de donante", target_fixture="datos")
def datos():
    return {
        "nombre": "Ana", "apellido": "Pérez", "email": "donante-cu16@prueba.cl",
        "password": "clave-1234", "confirmPassword": "clave-1234",
    }


@given("su correo ya pertenece a una organización")
def correo_registrado(crear_usuario, crear_organizacion, datos):
    crear_organizacion(crear_usuario(datos["email"], role=UserRole.ORG))


@given("su contraseña y confirmación tienen exactamente 6 caracteres")
def minima(datos):
    datos.update(password="123456", confirmPassword="123456")


@when("solicita registrar su cuenta", target_fixture="respuesta")
def registrar(client, datos):
    return client.post("/auth/register/donor", json=datos)


@then("se crea el donante con su contraseña protegida")
def creado(db, respuesta, datos):
    assert respuesta.status_code == 201, respuesta.text
    usuarios = db.scalars(select(User)).all()
    assert len(usuarios) == 1
    usuario = usuarios[0]
    assert usuario.role == UserRole.DONOR
    assert usuario.password_hash != datos["password"]
    assert verify_password(datos["password"], usuario.password_hash)
    payload = decode_access_token(respuesta.json()["access_token"])
    assert payload["sub"] == str(usuario.id)
    assert payload["role"] == "donor"


@then("recibe una sesión que permite consultar su perfil")
def sesion(client, respuesta, datos):
    token = respuesta.json()["access_token"]
    perfil = client.get("/me/donor", headers={"Authorization": f"Bearer {token}"})
    assert perfil.status_code == 200
    assert perfil.json()["email"] == datos["email"]


@then("se rechaza el registro sin crear otra cuenta")
def duplicado(db, respuesta):
    assert respuesta.status_code == 409
    usuarios = db.scalars(select(User)).all()
    assert len(usuarios) == 1
    assert usuarios[0].role == UserRole.ORG

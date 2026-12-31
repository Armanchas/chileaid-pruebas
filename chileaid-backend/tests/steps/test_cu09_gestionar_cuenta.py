import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import UserRole

pytestmark = pytest.mark.integracion
scenarios("../features/cu09_gestionar_cuenta.feature")


@given(parsers.parse('una cuenta de "{actor}" con sesión iniciada'), target_fixture="cuenta")
def cuenta(crear_usuario, crear_organizacion, autenticar, client, actor):
    rol = UserRole.DONOR if actor == "donante" else UserRole.ORG
    usuario = crear_usuario("cuenta-cu09@prueba.cl", role=rol, nombre="Ana", apellido="Pérez")
    ruta = "/me/donor"
    datos = {"nombre": "Ana Nueva", "apellido": "Soto"}
    if rol == UserRole.ORG:
        crear_organizacion(usuario, contacto_nombre="Ana", telefono="123", region="Biobío")
        ruta = "/org/profile"
        datos = {"contactoNombre": "Ana Nueva", "telefono": "999", "region": "Valparaíso"}
    headers = autenticar(usuario.email)
    anterior = client.get(ruta, headers=headers)
    assert anterior.status_code == 200
    return {"ruta": ruta, "headers": headers, "datos": datos, "anterior": anterior.json()}


@given(parsers.parse('el correo "{email}" pertenece a otra cuenta'))
def correo_ocupado(crear_usuario, email):
    crear_usuario(email)


@when(parsers.parse('actualiza sus datos con el correo "{email}"'), target_fixture="respuesta")
def actualizar(client, cuenta, email):
    return client.put(cuenta["ruta"], headers=cuenta["headers"], json={**cuenta["datos"], "email": email})


@when("intenta guardar el nombre de contacto con solo espacios", target_fixture="respuesta")
def contacto_vacio(client, cuenta):
    campo = "nombre" if cuenta["ruta"] == "/me/donor" else "contactoNombre"
    return client.put(cuenta["ruta"], headers=cuenta["headers"], json={
        **cuenta["datos"], "email": "cuenta-cu09@prueba.cl", campo: "   ",
    })


@then("los datos nuevos quedan guardados")
def persistidos(client, cuenta, respuesta):
    assert respuesta.status_code == 200, respuesta.text
    actual = client.get(cuenta["ruta"], headers=cuenta["headers"])
    assert actual.status_code == 200
    for clave, valor in {**cuenta["datos"], "email": "nuevo@prueba.cl"}.items():
        assert actual.json()[clave] == valor


@then("puede iniciar sesión usando el nuevo correo")
def nuevo_login(client):
    assert client.post("/auth/login", json={"email": "nuevo@prueba.cl", "password": "clave-1234"}).status_code == 200
    assert client.post("/auth/login", json={"email": "cuenta-cu09@prueba.cl", "password": "clave-1234"}).status_code == 401


def perfil_intacto(client, cuenta):
    actual = client.get(cuenta["ruta"], headers=cuenta["headers"])
    assert actual.status_code == 200
    assert actual.json() == cuenta["anterior"]


@then("se rechaza el correo ocupado sin cambiar el perfil")
def ocupado(client, cuenta, respuesta):
    assert respuesta.status_code == 409
    perfil_intacto(client, cuenta)


@then("se solicita corregir el campo sin cambiar el perfil")
def invalido(client, cuenta, respuesta):
    assert respuesta.status_code == 422
    perfil_intacto(client, cuenta)

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import OrganizationStatus, UserRole

pytestmark = pytest.mark.integracion
scenarios("../features/cu02_acceso_organizaciones.feature")


@given(parsers.parse('una organización en estado "{estado}" con sesión iniciada'), target_fixture="headers")
def organizacion(crear_usuario, crear_organizacion, autenticar, estado):
    usuario = crear_usuario("acceso-bdd@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=OrganizationStatus(estado))
    return autenticar(usuario.email)


@when("intenta consultar sus necesidades", target_fixture="respuesta")
def consultar_necesidades(client, headers):
    return client.get("/org/needs", headers=headers)


@then("se rechaza el acceso operativo con estado 403")
def acceso_rechazado(respuesta):
    assert respuesta.status_code == 403


@when("consulta su perfil y sus documentos", target_fixture="respuestas")
def consultar_acreditacion(client, headers):
    return [client.get(ruta, headers=headers) for ruta in ("/org/profile", "/org/documents")]


@then("puede consultar ambos sin recibir acceso operativo")
def acreditacion_permitida(client, headers, respuestas):
    assert all(respuesta.status_code == 200 for respuesta in respuestas)
    assert client.get("/org/needs", headers=headers).status_code == 403

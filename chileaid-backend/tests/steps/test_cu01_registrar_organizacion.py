from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import func, select

from app.models import ActivityLog, Organization, OrganizationStatus, User, UserRole
from tests.cu01_helpers import datos_registro

scenarios("../features/cu01_registrar_organizacion.feature")


@given("un formulario de organización con datos válidos", target_fixture="formulario")
def formulario_valido():
    return datos_registro()


@given(parsers.parse('un formulario sin RUT para la región "{region}"'),
       target_fixture="formulario")
def formulario_sin_rut(region):
    datos = datos_registro(region=region)
    datos.pop("rut")
    return datos


@given("el email de contacto ya está registrado")
def email_duplicado(crear_usuario, formulario):
    crear_usuario(formulario["email"])


@when("solicita el registro de la organización", target_fixture="respuesta")
def registrar(client, formulario):
    return client.post("/auth/register/org", json=formulario)


@when(parsers.parse('solicita otro registro para la región "{region}"'),
      target_fixture="respuesta")
def registrar_region_invalida(client, region):
    return client.post("/auth/register/org", json=datos_registro(
        email="otra.org@chileaid.cl", rut=None, region=region
    ))


@then(parsers.parse("la solicitud se acepta con código {codigo:d}"))
@then(parsers.parse("la solicitud se rechaza con código {codigo:d}"))
def codigo_respuesta(respuesta, codigo):
    assert respuesta.status_code == codigo, respuesta.text


@then("se crea la cuenta representante y la organización pendiente")
def organizacion_pendiente(db):
    usuario = db.scalar(select(User))
    organizacion = db.scalar(select(Organization))
    assert usuario.role == UserRole.ORG
    assert organizacion.user_id == usuario.id
    assert organizacion.estado == OrganizationStatus.PENDIENTE
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 1


@then("el registro no entrega una sesión")
def sin_sesion(client, respuesta):
    assert respuesta.json()["success"] is True
    assert respuesta.json().get("token") is None
    assert "access_token" not in respuesta.json()
    assert not respuesta.cookies
    assert client.get("/auth/me").status_code == 401


@then("no se crea una cuenta ni una organización adicional")
def sin_registros_adicionales(db, respuesta):
    assert "email" in respuesta.json()["detail"].lower()
    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert db.scalar(select(func.count()).select_from(Organization)) == 0
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 0


@then("la organización queda pendiente con RUT nulo")
def rut_opcional(db):
    organizacion = db.scalar(select(Organization))
    assert organizacion.rut is None
    assert organizacion.region == "Magallanes y de la Antártica Chilena"
    assert organizacion.estado == OrganizationStatus.PENDIENTE


@then("solo permanece el primer registro")
def primer_registro(db, respuesta):
    assert any(error["loc"][-1] == "region" for error in respuesta.json()["detail"])
    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert db.scalar(select(func.count()).select_from(Organization)) == 1
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 1

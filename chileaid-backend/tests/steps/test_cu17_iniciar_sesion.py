import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.core.limiter import limiter
from app.core.security import decode_access_token
from app.models import UserRole

scenarios("../features/cu17_iniciar_sesion.feature")

EMAIL = "usuario@prueba.cl"
PASSWORD = "clave-1234"


def intentar(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


@pytest.fixture
def limite_activo():
    limiter.reset()
    limiter.enabled = True
    yield
    limiter.reset()
    limiter.enabled = False


@given(parsers.parse('un usuario registrado como "{rol}"'))
def usuario_registrado(crear_usuario, rol):
    crear_usuario(EMAIL, PASSWORD, UserRole(rol))


@given("el límite de intentos de inicio de sesión está activo")
def activar_limite(limite_activo):
    pass


@when("inicia sesión con su contraseña correcta", target_fixture="respuesta")
@when("vuelve a intentarlo con su contraseña correcta", target_fixture="respuesta")
def ingresar(client):
    return intentar(client)


@when("intenta ingresar con una contraseña incorrecta", target_fixture="respuesta")
def contrasena_incorrecta(client):
    return intentar(client, password="otra-clave")


@when("intenta ingresar con un email que no está inscrito", target_fixture="respuesta")
def email_inexistente(client):
    return intentar(client, email="noexiste@prueba.cl")


@when(parsers.parse("falla {veces:d} intentos seguidos"))
def fallar_varias_veces(client, veces):
    for _ in range(veces):
        assert intentar(client, password="otra-clave").status_code == 401


@when("pasa la ventana de un minuto")
def expira_la_ventana():
    limiter.reset()


@then(parsers.parse('el sistema le entrega una sesión con el rol "{rol}"'))
def sesion_con_rol(respuesta, rol):
    assert respuesta.status_code == 200
    assert decode_access_token(respuesta.json()["access_token"])["role"] == rol


@then(parsers.parse('el sistema rechaza el acceso con el mensaje "{mensaje}"'))
def acceso_rechazado(respuesta, mensaje):
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"] == mensaje


@then("no se entrega ninguna sesión")
def sin_sesion(respuesta):
    assert "access_token" not in respuesta.json()


@then("el sistema bloquea el intento por exceso de solicitudes")
def intento_bloqueado(respuesta):
    assert respuesta.status_code == 429

from pytest_bdd import parsers, scenarios, then, when

scenarios("../features/estado_backend.feature")


@when("consulto la raíz de la API", target_fixture="respuesta")
def consultar_raiz(client):
    return client.get("/")


@then(parsers.parse("la respuesta es {codigo:d}"))
def respuesta_es(respuesta, codigo):
    assert respuesta.status_code == codigo


@then(parsers.parse('el mensaje es "{mensaje}"'))
def mensaje_es(respuesta, mensaje):
    assert respuesta.json()["message"] == mensaje

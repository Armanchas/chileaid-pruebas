import uuid

from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from app.models import Center, NeedStatus, UserRole

scenarios("../features/cu04_consultar_necesidades.feature")


def _crear_centro(crear_usuario, crear_organizacion, crear_centro, nombre, region):
    usuario = crear_usuario(f"{uuid.uuid4().hex[:8]}@prueba.cl", role=UserRole.ORG)
    organizacion = crear_organizacion(
        usuario, region=region, contacto_nombre="Ana Pérez", telefono="+56911111111"
    )
    return crear_centro(
        organizacion,
        nombre=nombre,
        direccion="Av. Ricardo Vicuña 250",
        horario_atencion="Lun-Vie 9:00-18:00",
    )


@given(
    parsers.parse(
        'el centro "{nombre}" de la región "{region}" con una necesidad activa de '
        '"{activa}" y una cerrada de "{cerrada}"'
    )
)
def centro_con_necesidades(
    crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad,
    nombre, region, activa, cerrada,
):
    centro = _crear_centro(crear_usuario, crear_organizacion, crear_centro, nombre, region)
    crear_necesidad(centro, crear_insumo(activa), cantidad_requerida=200,
                    cantidad_comprometida=50)
    crear_necesidad(centro, crear_insumo(cerrada), cantidad_requerida=50,
                    estado=NeedStatus.CERRADA)


@given(parsers.parse('el centro "{nombre}" de la región "{region}"'))
def centro_simple(crear_usuario, crear_organizacion, crear_centro, nombre, region):
    _crear_centro(crear_usuario, crear_organizacion, crear_centro, nombre, region)


@when(
    parsers.parse('el donante filtra el listado por la región "{region}" y el estado "{estado}"'),
    target_fixture="respuesta",
)
def filtrar_region_y_estado(client, region, estado):
    return client.get("/centers", params={"region": region, "estado": estado})


@when(
    parsers.parse('el donante filtra el listado por la región "{region}"'),
    target_fixture="respuesta",
)
def filtrar_region(client, region):
    return client.get("/centers", params={"region": region})


@when(parsers.parse('abre el detalle del centro "{nombre}"'), target_fixture="detalle")
def abrir_detalle(client, db, nombre):
    centro = db.scalar(select(Center).where(Center.nombre == nombre))
    return client.get(f"/centers/{centro.id}")


@when("el donante abre el detalle de un centro que no existe", target_fixture="respuestas")
def abrir_inexistente(client):
    centro_id = uuid.uuid4()
    return [client.get(f"/centers/{centro_id}"), client.get(f"/centers/{centro_id}/needs")]


@then(
    parsers.parse(
        'el listado muestra solo el centro "{nombre}" con su cobertura y estado'
    )
)
def listado_filtrado(respuesta, nombre):
    assert respuesta.status_code == 200
    centros = respuesta.json()
    assert [c["nombre"] for c in centros] == [nombre]
    assert centros[0]["cobertura"] == 20
    assert centros[0]["estado"] == "en_capacidad"


@then("ve su dirección, horario y contacto")
def detalle_con_contacto(detalle):
    assert detalle.status_code == 200
    data = detalle.json()
    assert data["direccion"] == "Av. Ricardo Vicuña 250"
    assert data["horario"] == "Lun-Vie 9:00-18:00"
    assert data["coordinador"] == "Ana Pérez"
    assert data["telefono"] == "+56911111111"


@then(
    parsers.parse(
        'las necesidades activas del centro son solo "{insumo}", con cantidad, urgencia y cobertura'
    )
)
def necesidades_activas(client, detalle, insumo):
    respuesta = client.get(f"/centers/{detalle.json()['id']}/needs")
    assert respuesta.status_code == 200
    necesidades = respuesta.json()
    assert [n["insumo"]["nombre"] for n in necesidades] == [insumo]
    assert necesidades[0]["cantidadRequerida"] == 200
    assert necesidades[0]["urgencia"] == "alta"
    assert necesidades[0]["cobertura"] == 25


@then("el sistema responde que el centro no fue encontrado")
def centro_no_encontrado(respuestas):
    for respuesta in respuestas:
        assert respuesta.status_code == 404
        assert respuesta.json()["detail"] == "El centro no existe"


@then("el sistema responde una lista vacía sin error")
def lista_vacia(respuesta):
    assert respuesta.status_code == 200
    assert respuesta.json() == []

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import UserRole
from tests.mapa_helpers import (
    crear_centro_sin_coordenadas,
    organizacion_sin_centro,
    simular_nominatim,
)

scenarios("../features/cu10_localizar_centros.feature")


@pytest.fixture
def emergencias():
    return {}


@given(parsers.parse('una emergencia activa llamada "{nombre}"'))
def emergencia_activa(crear_emergencia, emergencias, nombre):
    emergencias[nombre] = crear_emergencia(nombre=nombre)


@given("los siguientes centros de acopio georreferenciados:")
def centros_georreferenciados(
    datatable, crear_usuario, crear_organizacion, crear_centro, emergencias
):
    encabezado, *filas = datatable
    for i, fila in enumerate(filas):
        datos = dict(zip(encabezado, fila))
        organizacion = crear_organizacion(
            crear_usuario(f"org{i}-cu10@prueba.cl", role=UserRole.ORG),
            nombre=f"Organización {datos['centro']}",
            region=datos["region"],
        )
        emergencia = emergencias.get(datos["emergencia"])
        crear_centro(
            organizacion,
            nombre=datos["centro"],
            latitud=-36.5 - i / 10,
            longitud=-72.5 - i / 10,
            emergency_id=emergencia.id if emergencia else None,
        )


@given(
    parsers.parse('una organización aprobada de "{region}" sin centro registrado'),
    target_fixture="organizacion",
)
def organizacion_aprobada(crear_usuario, crear_organizacion, autenticar, region):
    return organizacion_sin_centro(crear_usuario, crear_organizacion, autenticar, region)


@given(
    parsers.parse("el servicio de geocodificación ubica la dirección en {lat:g}, {lon:g}"),
    target_fixture="consultas_nominatim",
)
def nominatim_ubica(monkeypatch, lat, lon):
    return simular_nominatim(
        monkeypatch, [{"lat": str(lat), "lon": str(lon), "display_name": "Concepción, Chile"}]
    )


@when(
    parsers.parse('el usuario filtra los centros por la región "{region}" y la emergencia "{emergencia}"'),
    target_fixture="respuesta",
)
def filtrar_por_region_y_emergencia(client, emergencias, region, emergencia):
    return client.get(
        "/centers",
        params={"region": region, "emergenciaId": str(emergencias[emergencia].id)},
    )


@when(
    parsers.parse('el usuario filtra los centros por la región "{region}"'),
    target_fixture="respuesta",
)
def filtrar_por_region(client, region):
    return client.get("/centers", params={"region": region})


@when(
    parsers.parse(
        'la organización crea su centro en "{direccion}" de "{zona}" sin indicar coordenadas'
    ),
    target_fixture="centro_creado",
)
def crear_centro_por_direccion(client, organizacion, direccion, zona):
    return crear_centro_sin_coordenadas(client, organizacion["headers"], direccion, zona)


@then(parsers.parse('el sistema entrega los centros "{nombres}"'))
def centros_entregados(respuesta, nombres):
    assert respuesta.status_code == 200
    assert sorted(c["nombre"] for c in respuesta.json()) == sorted(nombres.split(", "))


@then("cada centro entregado tiene latitud y longitud para ubicarlo en el mapa")
def centros_con_coordenadas(respuesta):
    assert all(
        c["latitud"] is not None and c["longitud"] is not None for c in respuesta.json()
    )


@then("el sistema entrega una lista vacía de centros")
def lista_vacia(respuesta):
    assert respuesta.status_code == 200
    assert respuesta.json() == []


@then(parsers.parse('el servicio de geocodificación recibe la consulta "{consulta}"'))
def consulta_recibida(consultas_nominatim, consulta):
    assert consultas_nominatim == [consulta]


@then(
    parsers.parse('el usuario que filtra por la región "{region}" ve ese centro en {lat:g}, {lon:g}')
)
def centro_ubicado(client, centro_creado, region, lat, lon):
    centros = {c["id"]: c for c in client.get("/centers", params={"region": region}).json()}
    centro = centros[centro_creado["id"]]
    assert centro["latitud"] == pytest.approx(lat)
    assert centro["longitud"] == pytest.approx(lon)

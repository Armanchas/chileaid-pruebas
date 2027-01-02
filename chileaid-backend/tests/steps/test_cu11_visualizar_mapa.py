import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import Urgencia, UserRole
from tests.mapa_helpers import (
    crear_centro_sin_coordenadas,
    organizacion_sin_centro,
    simular_nominatim,
)

scenarios("../features/cu11_visualizar_mapa.feature")


@given(
    parsers.parse('un centro georreferenciado "{centro}" de la organización "{organizacion}"'),
    target_fixture="centro",
)
def centro_georreferenciado(crear_usuario, crear_organizacion, crear_centro, centro, organizacion):
    org = crear_organizacion(
        crear_usuario("org-cu11@prueba.cl", role=UserRole.ORG), nombre=organizacion
    )
    return crear_centro(org, nombre=centro, zona="Coronel", latitud=-37.03, longitud=-73.15)


@given(
    parsers.parse(
        'el centro necesita "{insumo1}" con urgencia "{urg1}" y "{insumo2}" con urgencia "{urg2}"'
    )
)
def necesidades_con_urgencia(centro, crear_insumo, crear_necesidad, insumo1, urg1, insumo2, urg2):
    for nombre, urgencia in ((insumo1, urg1), (insumo2, urg2)):
        crear_necesidad(centro, crear_insumo(nombre=nombre), urgencia=Urgencia(urgencia))


@given(
    parsers.parse('el centro necesita {cantidad:d} unidades de "{insumo}"'),
    target_fixture="necesidad",
)
def necesidad_con_meta(centro, crear_insumo, crear_necesidad, cantidad, insumo):
    return crear_necesidad(centro, crear_insumo(nombre=insumo), cantidad_requerida=cantidad)


@given(parsers.parse("un donante compromete {cantidad:d} unidades para esa necesidad"))
def donante_compromete(client, crear_usuario, autenticar, necesidad, cantidad):
    if cantidad == 0:
        return
    crear_usuario("donante-cu11@prueba.cl", role=UserRole.DONOR)
    respuesta = client.post(
        "/donations",
        headers=autenticar("donante-cu11@prueba.cl"),
        json={"items": [{"needId": str(necesidad.id), "cantidad": cantidad}]},
    )
    assert respuesta.status_code == 201, respuesta.text


@given(
    parsers.parse('una organización aprobada de "{region}" sin centro registrado'),
    target_fixture="organizacion",
)
def organizacion_aprobada(crear_usuario, crear_organizacion, autenticar, region):
    return organizacion_sin_centro(crear_usuario, crear_organizacion, autenticar, region)


@given("el servicio de geocodificación no encuentra la dirección")
def nominatim_sin_resultados(monkeypatch):
    simular_nominatim(monkeypatch, [])


@when("el usuario carga los centros del mapa", target_fixture="marcadores")
def cargar_mapa(client):
    respuesta = client.get("/centers")
    assert respuesta.status_code == 200
    return {c["nombre"]: c for c in respuesta.json()}


@when(
    parsers.parse(
        'la organización crea su centro en "{direccion}" de "{zona}" sin indicar coordenadas'
    ),
    target_fixture="centro_creado",
)
def crear_centro_por_direccion(client, organizacion, direccion, zona):
    return crear_centro_sin_coordenadas(client, organizacion["headers"], direccion, zona)


@then(
    parsers.parse(
        'el marcador de "{nombre}" muestra su organización, zona, cobertura y estado "{estado}"'
    )
)
def marcador_completo(marcadores, nombre, estado):
    marcador = marcadores[nombre]
    assert marcador["organizacion"] == "Fundación Sur"
    assert marcador["zona"] == "Coronel"
    assert marcador["cobertura"] == 0
    assert marcador["estado"] == estado
    assert marcador["latitud"] == pytest.approx(-37.03)
    assert marcador["longitud"] == pytest.approx(-73.15)


@then(parsers.parse('sus necesidades urgentes aparecen en el orden "{orden}"'))
def orden_de_urgentes(marcadores, centro, orden):
    assert marcadores[centro.nombre]["necesidadesUrgentes"] == orden.split(", ")


@then("el usuario puede abrir el detalle del centro con sus necesidades")
def detalle_del_centro(client, centro):
    respuesta = client.get(f"/centers/{centro.id}")
    assert respuesta.status_code == 200
    assert len(respuesta.json()["necesidades"]) == 2


@then("el centro no tiene coordenadas para dibujar su marcador")
def sin_coordenadas(centro_creado):
    assert centro_creado["latitud"] is None
    assert centro_creado["longitud"] is None


@then("el centro sigue apareciendo en el listado con su nombre, organización y zona")
def sigue_en_listado(client, centro_creado):
    centros = {c["id"]: c for c in client.get("/centers").json()}
    centro = centros[centro_creado["id"]]
    assert centro["nombre"] == "Centro por dirección"
    assert centro["organizacion"] == "Fundación Mapa"
    assert centro["zona"] == "Coronel"
    assert centro["latitud"] is None


@then(
    parsers.parse('el marcador de "{nombre}" muestra cobertura {cobertura:d} y estado "{estado}"')
)
def saturacion(marcadores, nombre, cobertura, estado):
    assert marcadores[nombre]["cobertura"] == cobertura
    assert marcadores[nombre]["estado"] == estado

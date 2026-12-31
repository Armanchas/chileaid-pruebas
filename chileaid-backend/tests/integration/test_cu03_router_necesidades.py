import uuid

import pytest

from app.models import NeedStatus, OrganizationStatus, UserRole

pytestmark = pytest.mark.integracion


@pytest.fixture
def org(crear_usuario, crear_organizacion, crear_centro, autenticar):
    usuario = crear_usuario("org-router-cu03@prueba.cl", role=UserRole.ORG)
    organizacion = crear_organizacion(usuario, estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(organizacion)
    return {"headers": autenticar("org-router-cu03@prueba.cl"), "centro": centro}


@pytest.fixture
def headers_sin_centro(crear_usuario, crear_organizacion, autenticar):
    usuario = crear_usuario("org-sin-centro@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=OrganizationStatus.ACTIVA)
    return autenticar("org-sin-centro@prueba.cl")


NUEVA = {"cantidadRequerida": 10, "urgencia": "alta"}


@pytest.mark.parametrize(
    ("metodo", "ruta", "cuerpo"),
    [
        ("get", "/org/center", None),
        ("post", "/org/needs", {"insumoId": str(uuid.uuid4()), **NUEVA}),
        ("put", f"/org/needs/{uuid.uuid4()}", NUEVA),
        ("patch", f"/org/needs/{uuid.uuid4()}/cerrar", None),
    ],
)
def test_organizacion_sin_centro_recibe_404(client, headers_sin_centro, metodo, ruta, cuerpo):
    respuesta = client.request(metodo, ruta, headers=headers_sin_centro, json=cuerpo)

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"] == "La organización aún no tiene un centro registrado"


def test_listar_necesidades_sin_centro_devuelve_lista_vacia(client, headers_sin_centro):
    respuesta = client.get("/org/needs", headers=headers_sin_centro)

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_crear_necesidad_con_insumo_inexistente_404(client, org):
    respuesta = client.post(
        "/org/needs", headers=org["headers"], json={"insumoId": str(uuid.uuid4()), **NUEVA}
    )

    assert respuesta.status_code == 404


def test_necesidad_de_otro_centro_no_se_edita_ni_se_cierra(
    client, org, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    otra = crear_organizacion(crear_usuario("otra-org@prueba.cl", role=UserRole.ORG))
    ajena = crear_necesidad(crear_centro(otra, nombre="Centro ajeno"), crear_insumo())

    editar = client.put(f"/org/needs/{ajena.id}", headers=org["headers"], json=NUEVA)
    cerrar = client.patch(f"/org/needs/{ajena.id}/cerrar", headers=org["headers"])

    assert editar.status_code == 404
    assert cerrar.status_code == 404


def test_listar_necesidades_y_centro_con_totales(client, org, crear_insumo, crear_necesidad):
    crear_necesidad(
        org["centro"], crear_insumo(), cantidad_requerida=100, cantidad_comprometida=25
    )

    necesidades = client.get("/org/needs", headers=org["headers"])
    centro = client.get("/org/center", headers=org["headers"])

    assert necesidades.status_code == 200
    assert [n["cobertura"] for n in necesidades.json()] == [25]
    assert centro.status_code == 200
    assert len(centro.json()["necesidades"]) == 1
    assert centro.json()["totales"]["coberturaGeneral"] == 25


def test_catalogo_lista_solo_insumos_activos(client, org, crear_insumo):
    crear_insumo("Pañales", unidad="paquetes")
    crear_insumo("Velas", unidad="unidades", activo=False)

    respuesta = client.get("/org/catalog/insumos", headers=org["headers"])

    assert respuesta.status_code == 200
    assert [i["nombre"] for i in respuesta.json()] == ["Pañales"]


def test_cerrar_necesidad_y_segundo_cierre_409(client, org, crear_insumo, crear_necesidad):
    necesidad = crear_necesidad(org["centro"], crear_insumo(), estado=NeedStatus.ACTIVA)

    primero = client.patch(f"/org/needs/{necesidad.id}/cerrar", headers=org["headers"])
    segundo = client.patch(f"/org/needs/{necesidad.id}/cerrar", headers=org["headers"])

    assert primero.status_code == 200
    assert primero.json()["estado"] == "cerrada"
    assert segundo.status_code == 409


def test_donante_no_gestiona_necesidades(client, crear_usuario, autenticar):
    crear_usuario("donante-router-cu03@prueba.cl")
    headers = autenticar("donante-router-cu03@prueba.cl")

    respuesta = client.post(
        "/org/needs", headers=headers, json={"insumoId": str(uuid.uuid4()), **NUEVA}
    )

    assert respuesta.status_code == 403

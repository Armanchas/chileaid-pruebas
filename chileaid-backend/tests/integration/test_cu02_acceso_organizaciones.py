import pytest

from app.core.security import create_access_token
from app.models import OrganizationStatus, UserRole

pytestmark = pytest.mark.integracion


@pytest.mark.parametrize("estado", [
    OrganizationStatus.PENDIENTE,
    OrganizationStatus.RECHAZADA,
    OrganizationStatus.INACTIVA,
])
def test_organizacion_no_aprobada_no_puede_operar(
    client, crear_usuario, crear_organizacion, autenticar, estado
):
    usuario = crear_usuario("org-bloqueada@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=estado)
    headers = autenticar(usuario.email)

    for ruta in (
        "/org/center", "/org/needs",
        "/org/stock", "/org/lots", "/org/receptions/pending", "/org/catalog/insumos",
    ):
        respuesta = client.get(ruta, headers=headers)
        assert respuesta.status_code == 403, (ruta, respuesta.text)

    for metodo, ruta, datos in (
        ("POST", "/org/center", {"nombre": "Centro", "direccion": "Prat 100", "zona": "Biobío"}),
        ("POST", "/org/receptions/confirm", {"codigo": "CA-12345678"}),
    ):
        respuesta = client.request(metodo, ruta, headers=headers, json=datos)
        assert respuesta.status_code == 403, (ruta, respuesta.text)


def test_token_no_puede_usar_la_organizacion_de_otra_cuenta(
    client, crear_usuario, crear_organizacion
):
    propia = crear_usuario("propia@prueba.cl", role=UserRole.ORG)
    crear_organizacion(propia, estado=OrganizationStatus.ACTIVA)
    ajena = crear_organizacion(
        crear_usuario("ajena@prueba.cl", role=UserRole.ORG),
        estado=OrganizationStatus.ACTIVA,
    )
    token = create_access_token({
        "sub": str(propia.id), "role": "org", "organization_id": str(ajena.id),
    })

    respuesta = client.get("/org/needs", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 403


def test_it_18_desactivar_y_reactivar_aplica_al_token_ya_emitido(
    client, db, crear_usuario, crear_organizacion, autenticar
):
    crear_usuario("admin-estados@prueba.cl", role=UserRole.ADMIN)
    usuario = crear_usuario("org-estados@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, estado=OrganizationStatus.ACTIVA)
    headers_org = autenticar(usuario.email)
    headers_admin = autenticar("admin-estados@prueba.cl")

    assert client.get("/org/needs", headers=headers_org).status_code == 200
    respuesta = client.post(f"/admin/orgs/{org.id}/deactivate", headers=headers_admin)
    assert respuesta.status_code == 200
    db.refresh(org)
    assert org.estado == OrganizationStatus.INACTIVA
    assert client.get("/org/needs", headers=headers_org).status_code == 403

    respuesta = client.post(f"/admin/orgs/{org.id}/reactivate", headers=headers_admin)
    assert respuesta.status_code == 200
    db.refresh(org)
    assert org.estado == OrganizationStatus.ACTIVA
    assert client.get("/org/needs", headers=headers_org).status_code == 200

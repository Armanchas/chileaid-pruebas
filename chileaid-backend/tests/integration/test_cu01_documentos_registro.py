import pytest
from sqlalchemy import select

from app.models import OrganizationDocument, OrganizationStatus, UserRole

pytestmark = pytest.mark.integracion

RUTA = "/org/documents"


@pytest.fixture
def almacenamiento(monkeypatch):
    monkeypatch.setattr("app.services.document_service.generate_presigned_upload_url", lambda key: {
        "url": "https://storage.prueba.cl", "fields": {"key": key},
    })
    monkeypatch.setattr("app.services.document_service.generate_presigned_download_url", lambda key: f"https://storage.prueba.cl/{key}")


def test_it_19_pendiente_adjunta_documento_sin_operar(
    client, db, crear_usuario, crear_organizacion, autenticar, almacenamiento
):
    usuario = crear_usuario("pendiente-doc@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, estado=OrganizationStatus.PENDIENTE)
    headers = autenticar(usuario.email)

    assert client.get("/org/needs", headers=headers).status_code == 403
    respuesta = client.post(f"{RUTA}/upload-url", headers=headers, json={
        "nombreArchivo": "estatutos.pdf", "tipo": "pdf",
    })
    assert respuesta.status_code == 200, respuesta.text
    key = respuesta.json()["objectKey"]
    assert key.startswith(f"orgs/{org.id}/")
    respuesta = client.post(RUTA, headers=headers, json={
        "nombreArchivo": "estatutos.pdf", "tipo": "pdf", "objectKey": key,
    })
    assert respuesta.status_code == 201, respuesta.text
    documento = db.scalar(select(OrganizationDocument))
    assert documento.organization_id == org.id
    assert documento.ruta == key
    listado = client.get(RUTA, headers=headers)
    assert listado.status_code == 200
    assert listado.json()[0]["id"] == str(documento.id)
    db.refresh(org)
    assert org.estado == OrganizationStatus.PENDIENTE


@pytest.mark.parametrize("estado", [OrganizationStatus.RECHAZADA, OrganizationStatus.INACTIVA])
def test_documentos_bloqueados_para_rechazadas_e_inactivas(
    client, crear_usuario, crear_organizacion, autenticar, estado
):
    usuario = crear_usuario("no-pendiente@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=estado)
    respuesta = client.get(RUTA, headers=autenticar(usuario.email))
    assert respuesta.status_code == 403


@pytest.mark.parametrize("rol", [UserRole.DONOR, UserRole.ADMIN])
def test_otros_roles_no_adjuntan_documentos_del_registro(client, crear_usuario, autenticar, rol):
    usuario = crear_usuario("otro-rol@prueba.cl", role=rol)
    assert client.get(RUTA, headers=autenticar(usuario.email)).status_code == 403


def test_no_se_puede_adjuntar_un_archivo_de_otra_organizacion(
    client, db, crear_usuario, crear_organizacion, autenticar, almacenamiento
):
    usuario = crear_usuario("propietaria@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=OrganizationStatus.PENDIENTE)
    respuesta = client.post(RUTA, headers=autenticar(usuario.email), json={
        "nombreArchivo": "ajeno.pdf", "tipo": "pdf", "objectKey": "orgs/otra/ajeno.pdf",
    })
    assert respuesta.status_code == 403
    assert db.scalars(select(OrganizationDocument)).all() == []


@pytest.mark.parametrize("estado", [OrganizationStatus.PENDIENTE, OrganizationStatus.ACTIVA])
def test_perfil_disponible_para_pendiente_y_activa(client, crear_usuario, crear_organizacion, autenticar, estado):
    usuario = crear_usuario("perfil-permitido@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=estado)
    headers = autenticar(usuario.email)
    assert client.get("/org/profile", headers=headers).status_code == 200
    respuesta = client.put("/org/profile", headers=headers, json={
        "contactoNombre": "Ana", "email": usuario.email, "telefono": "123", "region": "Biobío",
    })
    assert respuesta.status_code == 200


@pytest.mark.parametrize("estado", [OrganizationStatus.RECHAZADA, OrganizationStatus.INACTIVA])
def test_perfil_bloqueado_para_rechazada_e_inactiva(client, crear_usuario, crear_organizacion, autenticar, estado):
    usuario = crear_usuario("perfil-bloqueado@prueba.cl", role=UserRole.ORG)
    crear_organizacion(usuario, estado=estado)
    assert client.get("/org/profile", headers=autenticar(usuario.email)).status_code == 403

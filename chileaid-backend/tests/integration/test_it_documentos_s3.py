import pytest
from botocore.exceptions import ClientError
from sqlalchemy import select

from app.models import DocumentType, OrganizationDocument, UserRole
from app.services import storage_service

pytestmark = pytest.mark.integracion


class _FakeS3Client:
    def __init__(self, fail_presign: bool = False):
        self.fail_presign = fail_presign
        self.upload_calls = []
        self.download_calls = []

    def generate_presigned_post(self, bucket, key, Fields=None, Conditions=None, ExpiresIn=3600):
        self.upload_calls.append({"bucket": bucket, "key": key, "expires": ExpiresIn})
        if self.fail_presign:
            raise ClientError(
                {"Error": {"Code": "InternalError", "Message": "S3 caída"}},
                "generate_presigned_post",
            )
        return {
            "url": f"https://s3.stub/{bucket}",
            "fields": {"key": key, "policy": "stub-policy"},
        }

    def generate_presigned_url(self, operation, Params=None, ExpiresIn=3600):
        self.download_calls.append({"operation": operation, "params": Params, "expires": ExpiresIn})
        return f"https://s3.stub/download/{Params['Key']}"


def test_it_3_documentos_s3_presigned_url_guardado_y_listado(
    client, db, crear_usuario, crear_organizacion, autenticar, monkeypatch
):
    """IT-3: routers/org -> document_service <-> storage_service (boto3) <-> BD."""
    usuario = crear_usuario("org-docs@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Org Documentos")

    monkeypatch.setenv("S3_ENDPOINT_URL", "https://s3.stub")
    monkeypatch.setenv("S3_BUCKET_NAME", "chileaid-docs")
    monkeypatch.setenv("S3_ACCESS_KEY", "test-key")
    monkeypatch.setenv("S3_SECRET_KEY", "test-secret")
    storage_service._s3_client = None

    fake_s3 = _FakeS3Client()
    monkeypatch.setattr("app.services.storage_service.boto3.client", lambda *a, **kw: fake_s3)

    headers = autenticar("org-docs@prueba.cl")

    resp_url = client.post(
        "/org/documents/upload-url",
        headers=headers,
        json={"nombreArchivo": "estatutos.pdf", "tipo": "pdf"},
    )
    assert resp_url.status_code == 200, resp_url.text
    url_data = resp_url.json()
    object_key = url_data["objectKey"]
    assert url_data["presignedPost"]["url"] == "https://s3.stub/chileaid-docs"
    assert object_key.startswith(f"orgs/{org.id}/")
    assert object_key.endswith("_estatutos.pdf")

    resp_save = client.post(
        "/org/documents",
        headers=headers,
        json={
            "nombreArchivo": "estatutos.pdf",
            "objectKey": object_key,
            "tipo": "pdf",
        },
    )
    assert resp_save.status_code == 201, resp_save.text
    saved = resp_save.json()
    assert saved["nombreArchivo"] == "estatutos.pdf"
    assert saved["tipo"] == "pdf"
    assert saved["url"] == f"https://s3.stub/download/{object_key}"

    resp_list = client.get("/org/documents", headers=headers)
    assert resp_list.status_code == 200
    docs_api = resp_list.json()
    assert len(docs_api) == 1
    assert docs_api[0]["url"] == f"https://s3.stub/download/{object_key}"

    # Efectos laterales sobre el cliente S3 stubbeado
    assert len(fake_s3.upload_calls) == 1
    assert fake_s3.upload_calls[0]["bucket"] == "chileaid-docs"
    assert len(fake_s3.download_calls) == 2  # save_document + list_org_documents

    # Estado en BD: registro en organization_documents
    docs_db = db.scalars(
        select(OrganizationDocument).where(OrganizationDocument.organization_id == org.id)
    ).all()
    assert len(docs_db) == 1
    assert docs_db[0].nombre_archivo == "estatutos.pdf"
    assert docs_db[0].ruta == object_key
    assert docs_db[0].tipo == DocumentType.PDF


def test_it_4_error_s3_sin_config_o_client_error_no_ensucia_bd(
    client, db, crear_usuario, crear_organizacion, autenticar, monkeypatch
):
    """IT-4: falta de configuración S3 / ClientError -> 503; tipo inválido -> 422; 0 filas en BD."""
    usuario = crear_usuario("org-s3err@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Org Sin S3")
    headers = autenticar("org-s3err@prueba.cl")

    # Variante A: variables S3_* ausentes -> 503
    monkeypatch.delenv("S3_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("S3_BUCKET_NAME", raising=False)
    storage_service._s3_client = None

    resp_no_cfg = client.post(
        "/org/documents/upload-url",
        headers=headers,
        json={"nombreArchivo": "rut.pdf", "tipo": "pdf"},
    )
    assert resp_no_cfg.status_code == 503

    # Variante B: ClientError desde S3 -> 503
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://s3.stub")
    monkeypatch.setenv("S3_BUCKET_NAME", "chileaid-docs")
    storage_service._s3_client = None
    fake_s3_fail = _FakeS3Client(fail_presign=True)
    monkeypatch.setattr("app.services.storage_service.boto3.client", lambda *a, **kw: fake_s3_fail)

    resp_client_err = client.post(
        "/org/documents/upload-url",
        headers=headers,
        json={"nombreArchivo": "rut.pdf", "tipo": "pdf"},
    )
    assert resp_client_err.status_code == 503

    # Variante C: tipo inválido al guardar registro -> 422
    resp_tipo = client.post(
        "/org/documents",
        headers=headers,
        json={
            "nombreArchivo": "virus.exe",
            "objectKey": f"orgs/{org.id}/virus.exe",
            "tipo": "exe",
        },
    )
    assert resp_tipo.status_code == 422

    # BD intacta: 0 documentos registrados
    docs_db = db.scalars(
        select(OrganizationDocument).where(OrganizationDocument.organization_id == org.id)
    ).all()
    assert docs_db == []

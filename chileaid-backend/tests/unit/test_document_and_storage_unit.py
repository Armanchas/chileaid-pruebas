import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException

from app.models import DocumentType, OrganizationDocument, UserRole
from app.services import document_service, storage_service

pytestmark = pytest.mark.unit


class _StubS3Client:
    def __init__(self, fail: bool = False):
        self.fail = fail

    def generate_presigned_post(self, bucket, key, Fields=None, Conditions=None, ExpiresIn=3600):
        if self.fail:
            raise ClientError(
                {"Error": {"Code": "InternalError", "Message": "fallo"}},
                "generate_presigned_post",
            )
        return {"url": f"https://s3.test/{bucket}", "fields": {"key": key}}

    def generate_presigned_url(self, operation, Params=None, ExpiresIn=3600):
        if self.fail:
            raise ClientError(
                {"Error": {"Code": "AccessDenied", "Message": "denegado"}},
                "generate_presigned_url",
            )
        return f"https://s3.test/{Params['Bucket']}/{Params['Key']}"


def test_storage_get_client_sin_variables_lanza_503(monkeypatch):
    monkeypatch.delenv("S3_ENDPOINT_URL", raising=False)
    monkeypatch.delenv("S3_BUCKET_NAME", raising=False)
    storage_service._s3_client = None

    with pytest.raises(HTTPException) as exc:
        storage_service._get_client()

    assert exc.value.status_code == 503


def test_storage_presigned_upload_y_download_exito_y_error(monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://s3.test")
    monkeypatch.setenv("S3_BUCKET_NAME", "bucket-test")
    monkeypatch.setenv("S3_ACCESS_KEY", "ak")
    monkeypatch.setenv("S3_SECRET_KEY", "sk")

    creaciones = []

    def fake_boto_client(*args, **kwargs):
        stub = _StubS3Client(fail=False)
        creaciones.append(stub)
        return stub

    storage_service._s3_client = None
    monkeypatch.setattr("app.services.storage_service.boto3.client", fake_boto_client)

    up = storage_service.generate_presigned_upload_url("orgs/1/a.pdf")
    down = storage_service.generate_presigned_download_url("orgs/1/a.pdf")
    assert up["url"] == "https://s3.test/bucket-test"
    assert down == "https://s3.test/bucket-test/orgs/1/a.pdf"
    assert len(creaciones) == 1  # singleton cacheado

    storage_service._s3_client = _StubS3Client(fail=True)
    assert storage_service.generate_presigned_upload_url("orgs/1/a.pdf") is None
    assert storage_service.generate_presigned_download_url("orgs/1/a.pdf") is None


def test_document_service_upload_save_y_list(
    db, crear_usuario, crear_organizacion, monkeypatch
):
    u = crear_usuario("doc-unit@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u)

    monkeypatch.setattr(
        "app.services.document_service.generate_presigned_upload_url",
        lambda key: {"url": "https://s3.test/up", "fields": {"key": key}},
    )
    upload_resp = document_service.get_upload_url(org.id, "acta.pdf")
    assert upload_resp.object_key.startswith(f"orgs/{org.id}/")
    assert upload_resp.presigned_post.url == "https://s3.test/up"

    monkeypatch.setattr(
        "app.services.document_service.generate_presigned_upload_url",
        lambda key: None,
    )
    with pytest.raises(HTTPException) as exc_503:
        document_service.get_upload_url(org.id, "acta.pdf")
    assert exc_503.value.status_code == 503

    monkeypatch.setattr(
        "app.services.document_service.generate_presigned_download_url",
        lambda ruta: f"https://s3.test/dl/{ruta}",
    )
    saved = document_service.save_document(
        db, org.id, "acta.pdf", upload_resp.object_key, "pdf"
    )
    assert saved.tipo == "pdf"
    assert saved.url == f"https://s3.test/dl/{upload_resp.object_key}"

    with pytest.raises(HTTPException) as exc_422:
        document_service.save_document(db, org.id, "malo.txt", "k", "txt")
    assert exc_422.value.status_code == 422

    # Si falla la firma de descarga, list_org_documents devuelve url vacía ""
    monkeypatch.setattr(
        "app.services.document_service.generate_presigned_download_url",
        lambda ruta: None,
    )
    docs = document_service.list_org_documents(db, org.id)
    assert len(docs) == 1
    assert docs[0].url == ""
    assert db.query(OrganizationDocument).filter_by(organization_id=org.id).one().tipo == DocumentType.PDF

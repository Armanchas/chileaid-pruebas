import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import DocumentType, OrganizationDocument, TipoCentro, UserRole
from app.services import storage_service

scenarios("../features/cu14_gestionar_perfil_institucional.feature")


@pytest.fixture
def ctx():
    return {}


class _FakeS3Client:
    def generate_presigned_post(self, bucket, key, Fields=None, Conditions=None, ExpiresIn=3600):
        return {
            "url": "https://s3.stub/chileaid-docs",
            "fields": {"key": key, "policy": "stub-policy"},
        }

    def generate_presigned_url(self, operation, Params=None, ExpiresIn=3600):
        return f"https://s3.stub/download/{Params['Key']}"


@given(parsers.parse('una organización activa "{nombre}" con RUT "{rut}" y tipo "{tipo}" con sesión iniciada'))
def organizacion_activa(
    db, crear_usuario, crear_organizacion, autenticar, ctx, nombre, rut, tipo
):
    usuario = crear_usuario("org-cu14@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(
        usuario,
        nombre=nombre,
        rut=rut,
        tipo_centro=TipoCentro(tipo),
        contacto_nombre="María Pérez",
        telefono="+56911112222",
        region="Biobío",
    )
    headers = autenticar(usuario.email)
    ctx.update(
        user=usuario,
        org=org,
        headers=headers,
        contacto_inicial={
            "contactoNombre": "María Pérez",
            "email": usuario.email,
            "telefono": "+56911112222",
            "region": "Biobío",
        },
    )


@given(parsers.parse('el documento "{nombre}" registrado para la organización'))
def documento_registrado(db, ctx, nombre):
    db.add(OrganizationDocument(
        organization_id=ctx["org"].id,
        nombre_archivo=nombre,
        ruta=f"orgs/{ctx['org'].id}/{nombre}",
        tipo=DocumentType.PDF,
    ))
    db.commit()


@given(parsers.parse('la cuenta "{email}" pertenece a otra cuenta'))
def otra_cuenta(crear_usuario, email):
    crear_usuario(email, role=UserRole.DONOR)


@given("un almacenamiento de documentos disponible")
def almacenamiento_disponible(monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://s3.stub")
    monkeypatch.setenv("S3_BUCKET_NAME", "chileaid-docs")
    monkeypatch.setenv("S3_ACCESS_KEY", "test-key")
    monkeypatch.setenv("S3_SECRET_KEY", "test-secret")
    storage_service._s3_client = None
    monkeypatch.setattr(
        "app.services.storage_service.boto3.client", lambda *a, **kw: _FakeS3Client()
    )


@when("consulta su perfil institucional", target_fixture="respuesta")
def consultar_perfil(client, ctx):
    return client.get("/org/profile", headers=ctx["headers"])


@when(
    parsers.parse('actualiza sus datos de contacto a "{contacto}", "{email}", "{telefono}" y región "{region}"'),
    target_fixture="respuesta",
)
def actualizar_contacto(client, ctx, contacto, email, telefono, region):
    return client.put(
        "/org/profile",
        json={
            "contactoNombre": contacto,
            "email": email,
            "telefono": telefono,
            "region": region,
        },
        headers=ctx["headers"],
    )


@when(parsers.parse('solicita una URL de subida para el documento "{nombre}"'), target_fixture="respuesta")
def solicitar_url_subida(client, ctx, nombre):
    return client.post(
        "/org/documents/upload-url",
        json={"nombreArchivo": nombre, "tipo": "pdf"},
        headers=ctx["headers"],
    )


@when(
    parsers.parse('registra el documento "{nombre}" de tipo "{tipo}" con la clave entregada'),
    target_fixture="respuesta",
)
def registrar_documento(client, ctx, nombre, tipo):
    return client.post(
        "/org/documents",
        json={
            "nombreArchivo": nombre,
            "objectKey": ctx["object_key"],
            "tipo": tipo,
        },
        headers=ctx["headers"],
    )


@then(parsers.parse('el perfil muestra la identidad "{nombre}", tipo "{tipo}", RUT "{rut}" y estado "{estado}"'))
def identidad_mostrada(respuesta, ctx, nombre, tipo, rut, estado):
    assert respuesta.status_code == 200, respuesta.text
    perfil = respuesta.json()
    assert perfil["id"] == str(ctx["org"].id)
    assert perfil["nombre"] == nombre
    assert perfil["tipo"] == tipo
    assert perfil["rut"] == rut
    assert perfil["estado"] == estado


@then(parsers.parse('el perfil muestra la fecha de registro y el documento "{nombre}"'))
def fecha_y_documento(respuesta, ctx, nombre):
    perfil = respuesta.json()
    assert perfil["fechaRegistro"] == ctx["org"].created_at.date().isoformat()
    assert perfil["documentacion"] == nombre


@then(parsers.parse('los datos de contacto quedan guardados con el email de acceso "{email}"'))
def contacto_guardado(client, respuesta, autenticar, ctx, email):
    assert respuesta.status_code == 200, respuesta.text
    perfil = respuesta.json()
    assert perfil["contactoNombre"] == "Carolina Díaz"
    assert perfil["email"] == email
    assert perfil["telefono"] == "+56922223333"
    assert perfil["region"] == "Biobío"
    assert autenticar(email)["Authorization"].startswith("Bearer ")


@then("la identidad de la organización permanece sin cambios")
def identidad_inmutable(client, ctx):
    perfil = client.get("/org/profile", headers=ctx["headers"]).json()
    assert perfil["nombre"] == ctx["org"].nombre
    assert perfil["tipo"] == ctx["org"].tipo_centro.value
    assert perfil["rut"] == ctx["org"].rut
    assert perfil["estado"] == ctx["org"].estado.value


@then(parsers.parse('el sistema rechaza el cambio con estado {status:d} y el mensaje "{mensaje}"'))
def cambio_rechazado(respuesta, status, mensaje):
    assert respuesta.status_code == status
    assert respuesta.json()["detail"] == mensaje


@then("los datos de contacto y el email de acceso permanecen sin cambios")
def contacto_sin_cambios(client, autenticar, ctx):
    perfil = client.get("/org/profile", headers=ctx["headers"]).json()
    for campo, valor in ctx["contacto_inicial"].items():
        assert perfil[campo] == valor
    assert autenticar(ctx["contacto_inicial"]["email"])["Authorization"].startswith("Bearer ")


@then("el sistema entrega una URL prefirmada de subida para la organización")
def url_prefirmada(respuesta, ctx):
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    object_key = datos["objectKey"]
    assert object_key.startswith(f"orgs/{ctx['org'].id}/")
    assert object_key.endswith("_certificado.pdf")
    assert datos["presignedPost"]["url"] == "https://s3.stub/chileaid-docs"
    assert datos["presignedPost"]["fields"]["key"] == object_key
    ctx["object_key"] = object_key


@then(parsers.parse('el perfil y el listado de la organización muestran el documento "{nombre}" con URL de descarga'))
def documento_disponible(client, respuesta, ctx, nombre):
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["nombreArchivo"] == nombre
    assert respuesta.json()["url"] == f"https://s3.stub/download/{ctx['object_key']}"

    perfil = client.get("/org/profile", headers=ctx["headers"]).json()
    assert perfil["documentacion"] == nombre

    documentos = client.get("/org/documents", headers=ctx["headers"]).json()
    assert len(documentos) == 1
    assert documentos[0]["nombreArchivo"] == nombre
    assert documentos[0]["tipo"] == "pdf"
    assert documentos[0]["url"] == f"https://s3.stub/download/{ctx['object_key']}"


@then(parsers.parse('el administrador puede consultar el documento "{nombre}" de la organización'))
def documento_visible_admin(client, crear_usuario, autenticar, ctx, nombre):
    admin = crear_usuario("admin-cu14@prueba.cl", role=UserRole.ADMIN)
    headers_admin = autenticar(admin.email)
    resp = client.get(f"/admin/orgs/{ctx['org'].id}/documents", headers=headers_admin)
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) == 1
    assert resp.json()[0]["nombreArchivo"] == nombre
    assert resp.json()[0]["url"] == f"https://s3.stub/download/{ctx['object_key']}"

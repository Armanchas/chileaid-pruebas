import pytest
from sqlalchemy import func, select

from app.models import (
    ActivityLog,
    ActivityType,
    Organization,
    OrganizationStatus,
    User,
    UserRole,
)
from app.services.admin_service import approve_org

pytestmark = pytest.mark.integracion


def test_it_9_registro_org_donante_y_edicion_de_perfiles(client, db):
    """IT-9: routers/auth + routers/org + routers/donor -> org_service + donor_service + activity_service <-> BD."""
    # 1) Registro de organización (CU-01): User + Organization pendiente + ActivityLog
    resp_org = client.post(
        "/auth/register/org",
        json={
            "nombre": "Fundación Ayuda Sur",
            "tipoCentro": "centro_acopio",
            "rut": "76.123.456-7",
            "direccion": "Av. O'Higgins 450",
            "contactoNombre": "María Pérez",
            "email": "org-it9@prueba.cl",
            "telefono": "+56911112222",
            "region": "Biobío",
            "password": "clave-segura-1",
            "confirmPassword": "clave-segura-1",
        },
    )
    assert resp_org.status_code == 201, resp_org.text
    assert resp_org.json() == {"success": True, "token": None}

    user_org_db = db.scalar(select(User).where(User.email == "org-it9@prueba.cl"))
    org_db = db.scalar(select(Organization).where(Organization.user_id == user_org_db.id))
    assert user_org_db.role == UserRole.ORG
    assert org_db.estado == OrganizationStatus.PENDIENTE
    assert org_db.region == "Biobío"

    # Efecto lateral: evento ORG_REGISTRADA en activity_log
    log_db = db.scalar(
        select(ActivityLog).where(ActivityLog.organization_id == org_db.id)
    )
    assert log_db is not None
    assert log_db.tipo == ActivityType.ORG_REGISTRADA

    # La organización debe estar aprobada antes de operar.
    approve_org(db, org_db.id)

    # 2) Login y actualización de perfil de organización (CU-09 / CU-14)
    token_org = client.post(
        "/auth/login",
        json={"email": "org-it9@prueba.cl", "password": "clave-segura-1"},
    ).json()["access_token"]
    headers_org = {"Authorization": f"Bearer {token_org}"}

    resp_get_org = client.get("/org/profile", headers=headers_org)
    assert resp_get_org.status_code == 200
    assert resp_get_org.json()["rut"] == "76.123.456-7"

    resp_put_org = client.put(
        "/org/profile",
        headers=headers_org,
        json={
            "contactoNombre": "María Pérez Actualizada",
            "email": "org-nuevo@prueba.cl",
            "telefono": "+56933334444",
            "region": "Valparaíso",
        },
    )
    assert resp_put_org.status_code == 200, resp_put_org.text
    assert resp_put_org.json()["region"] == "Valparaíso"
    assert resp_put_org.json()["email"] == "org-nuevo@prueba.cl"

    db.expire_all()
    assert db.get(Organization, org_db.id).region == "Valparaíso"
    assert db.get(User, user_org_db.id).email == "org-nuevo@prueba.cl"

    # 3) Registro de donante particular (CU-16): emite token inmediato
    resp_donor = client.post(
        "/auth/register/donor",
        json={
            "nombre": "Carlos",
            "apellido": "Rojas",
            "email": "donante-it9@prueba.cl",
            "password": "clave-donante-1",
            "confirmPassword": "clave-donante-1",
        },
    )
    assert resp_donor.status_code == 201, resp_donor.text
    token_donor = resp_donor.json()["access_token"]
    headers_donor = {"Authorization": f"Bearer {token_donor}"}

    resp_me = client.get("/auth/me", headers=headers_donor)
    assert resp_me.status_code == 200
    assert resp_me.json()["role"] == "donor"

    # 4) Consulta y edición de perfil de donante (CU-09)
    resp_get_donor = client.get("/me/donor", headers=headers_donor)
    assert resp_get_donor.status_code == 200
    assert resp_get_donor.json()["nombre"] == "Carlos"

    resp_put_donor = client.put(
        "/me/donor",
        headers=headers_donor,
        json={
            "nombre": "Carlos Andrés",
            "apellido": "Rojas Soto",
            "email": "donante-nuevo@prueba.cl",
        },
    )
    assert resp_put_donor.status_code == 200, resp_put_donor.text
    assert resp_put_donor.json()["email"] == "donante-nuevo@prueba.cl"

    db.expire_all()
    donor_db = db.scalar(select(User).where(User.email == "donante-nuevo@prueba.cl"))
    assert donor_db is not None
    assert donor_db.nombre == "Carlos Andrés"


def test_it_10_errores_email_duplicado_en_registro_y_perfiles(
    client, db, crear_usuario, crear_organizacion, autenticar
):
    """IT-10: errores 409 por email duplicado no dejan filas ni eventos huérfanos en BD."""
    u_org = crear_usuario("ocupado-org@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org, nombre="Org Existente", contacto_nombre="Ana", telefono="123")
    u_donor = crear_usuario(
        "ocupado-donor@prueba.cl", role=UserRole.DONOR, nombre="Luis", apellido="Díaz"
    )

    # 1) Registro de org con email ya usado -> 409 y 0 activity_log nuevos
    resp_dup_org = client.post(
        "/auth/register/org",
        json={
            "nombre": "Org Duplicada",
            "tipoCentro": "centro_acopio",
            "direccion": "Calle Falsa 123",
            "contactoNombre": "Pedro",
            "email": "ocupado-org@prueba.cl",
            "telefono": "+56900001111",
            "region": "Biobío",
            "password": "clave-segura-1",
            "confirmPassword": "clave-segura-1",
        },
    )
    assert resp_dup_org.status_code == 409

    # 2) Registro de donante con email ocupado por la org -> 409
    resp_dup_donor = client.post(
        "/auth/register/donor",
        json={
            "nombre": "Intento",
            "apellido": "Duplicado",
            "email": "ocupado-org@prueba.cl",
            "password": "clave-donante-1",
            "confirmPassword": "clave-donante-1",
        },
    )
    assert resp_dup_donor.status_code == 409

    # 3) Edición de perfil intentando tomar email de otra cuenta -> 409 sin mutar BD
    headers_donor = autenticar("ocupado-donor@prueba.cl")
    resp_put_donor_409 = client.put(
        "/me/donor",
        headers=headers_donor,
        json={
            "nombre": "Luis Editado",
            "apellido": "Díaz",
            "email": "ocupado-org@prueba.cl",
        },
    )
    assert resp_put_donor_409.status_code == 409

    headers_org = autenticar("ocupado-org@prueba.cl")
    resp_put_org_409 = client.put(
        "/org/profile",
        headers=headers_org,
        json={
            "contactoNombre": "Ana Editada",
            "email": "ocupado-donor@prueba.cl",
            "telefono": "999",
            "region": "Biobío",
        },
    )
    assert resp_put_org_409.status_code == 409

    # Verificación en BD: nada se creó ni se modificó
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(User)) == 2
    assert db.scalar(select(func.count()).select_from(Organization)) == 1
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 0
    assert db.get(User, u_donor.id).nombre == "Luis"
    assert db.get(Organization, org.id).contacto_nombre == "Ana"

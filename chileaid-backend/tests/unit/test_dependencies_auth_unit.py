import uuid

import pytest
from fastapi import HTTPException

from app.core.security import create_access_token
from app.dependencies.auth import (
    get_current_organization_id,
    get_current_user,
    get_profile_organization_id,
    require_active_organization_or_admin,
    require_role,
)
from app.models import OrganizationStatus, UserRole

pytestmark = pytest.mark.unit


def test_get_current_user_valido_y_errores_401(db, crear_usuario):
    usuario = crear_usuario("dep-user@prueba.cl", role=UserRole.DONOR)
    token_ok = create_access_token({"sub": str(usuario.id), "role": "donor"})

    resuelto = get_current_user(token=token_ok, db=db)
    assert resuelto.id == usuario.id

    tokens_invalidos = [
        "token-corrupto",
        create_access_token({"role": "donor"}),
        create_access_token({"sub": "no-es-uuid"}),
        create_access_token({"sub": str(uuid.uuid4())}),
    ]
    for token in tokens_invalidos:
        with pytest.raises(HTTPException) as exc:
            get_current_user(token=token, db=db)
        assert exc.value.status_code == 401
        assert exc.value.detail == "Credenciales inválidas"


def test_require_role_permite_o_rechaza_403(db, crear_usuario):
    admin = crear_usuario("dep-admin@prueba.cl", role=UserRole.ADMIN)
    donor = crear_usuario("dep-donor@prueba.cl", role=UserRole.DONOR)
    checker = require_role(UserRole.ADMIN)

    assert checker(admin).id == admin.id

    with pytest.raises(HTTPException) as exc:
        checker(donor)
    assert exc.value.status_code == 403
    assert exc.value.detail == "No tienes permisos para realizar esta acción"


def test_get_current_organization_id_valida_token_dueno_y_estado(
    db, crear_usuario, crear_organizacion
):
    u_org = crear_usuario("dep-org@prueba.cl", role=UserRole.ORG)
    u_otra = crear_usuario("dep-otra-org@prueba.cl", role=UserRole.ORG)
    org_activa = crear_organizacion(
        u_org, nombre="Org Activa", estado=OrganizationStatus.ACTIVA
    )
    org_ajena = crear_organizacion(
        u_otra, nombre="Org Ajena", estado=OrganizationStatus.ACTIVA
    )

    token_ok = create_access_token(
        {"sub": str(u_org.id), "role": "org", "organization_id": str(org_activa.id)}
    )
    assert get_current_organization_id(u_org, token_ok, db) == org_activa.id

    casos_sin_org = [
        "token-invalido",
        create_access_token({"sub": str(u_org.id), "role": "org"}),
    ]
    for token in casos_sin_org:
        with pytest.raises(HTTPException) as exc:
            get_current_organization_id(u_org, token, db)
        assert exc.value.status_code == 403
        assert exc.value.detail == "El token no tiene una organización asociada"

    token_uuid_malo = create_access_token(
        {"sub": str(u_org.id), "role": "org", "organization_id": "no-es-uuid"}
    )
    with pytest.raises(HTTPException) as exc_uuid:
        get_current_organization_id(u_org, token_uuid_malo, db)
    assert exc_uuid.value.status_code == 403
    assert exc_uuid.value.detail == "El token no tiene una organización válida"

    token_ajena = create_access_token(
        {"sub": str(u_org.id), "role": "org", "organization_id": str(org_ajena.id)}
    )
    with pytest.raises(HTTPException) as exc_ajena:
        get_current_organization_id(u_org, token_ajena, db)
    assert exc_ajena.value.status_code == 403

    for estado in (
        OrganizationStatus.PENDIENTE,
        OrganizationStatus.RECHAZADA,
        OrganizationStatus.INACTIVA,
    ):
        u_est = crear_usuario(f"dep-{estado.value}@prueba.cl", role=UserRole.ORG)
        org_est = crear_organizacion(u_est, nombre=f"Org {estado.value}", estado=estado)
        token_est = create_access_token(
            {"sub": str(u_est.id), "role": "org", "organization_id": str(org_est.id)}
        )
        with pytest.raises(HTTPException) as exc_est:
            get_current_organization_id(u_est, token_est, db)
        assert exc_est.value.status_code == 403
        assert exc_est.value.detail == "La organización debe estar aprobada y activa"


def test_get_profile_organization_id_acepta_pendiente_y_activa_rechaza_bloqueadas(
    db, crear_usuario, crear_organizacion
):
    for estado in (OrganizationStatus.ACTIVA, OrganizationStatus.PENDIENTE):
        u = crear_usuario(f"prof-{estado.value}@prueba.cl", role=UserRole.ORG)
        org = crear_organizacion(u, nombre=f"Prof {estado.value}", estado=estado)
        token = create_access_token(
            {"sub": str(u.id), "role": "org", "organization_id": str(org.id)}
        )
        assert get_profile_organization_id(u, token, db) == org.id

    for estado in (OrganizationStatus.RECHAZADA, OrganizationStatus.INACTIVA):
        u = crear_usuario(f"prof-no-{estado.value}@prueba.cl", role=UserRole.ORG)
        org = crear_organizacion(u, nombre=f"ProfNo {estado.value}", estado=estado)
        token = create_access_token(
            {"sub": str(u.id), "role": "org", "organization_id": str(org.id)}
        )
        with pytest.raises(HTTPException) as exc:
            get_profile_organization_id(u, token, db)
        assert exc.value.status_code == 403


def test_require_active_organization_or_admin_valida_ambos_roles(
    db, crear_usuario, crear_organizacion
):
    admin = crear_usuario("cat-admin@prueba.cl", role=UserRole.ADMIN)
    assert require_active_organization_or_admin(admin, "irrelevant", db).id == admin.id

    u_activa = crear_usuario("cat-org-ok@prueba.cl", role=UserRole.ORG)
    org_ok = crear_organizacion(u_activa, estado=OrganizationStatus.ACTIVA)
    token_ok = create_access_token(
        {"sub": str(u_activa.id), "role": "org", "organization_id": str(org_ok.id)}
    )
    assert require_active_organization_or_admin(u_activa, token_ok, db).id == u_activa.id

    u_pend = crear_usuario("cat-org-pend@prueba.cl", role=UserRole.ORG)
    org_pend = crear_organizacion(u_pend, estado=OrganizationStatus.PENDIENTE)
    token_pend = create_access_token(
        {"sub": str(u_pend.id), "role": "org", "organization_id": str(org_pend.id)}
    )
    with pytest.raises(HTTPException) as exc:
        require_active_organization_or_admin(u_pend, token_pend, db)
    assert exc.value.status_code == 403

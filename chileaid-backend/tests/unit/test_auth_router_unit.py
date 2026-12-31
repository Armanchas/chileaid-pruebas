import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core.security import decode_access_token
from app.models import Organization, OrganizationStatus, TipoCentro, User, UserRole
from app.routers.auth import get_me, login, register_donor_endpoint, register_org
from app.schemas.auth import LoginRequest, OrgRegisterRequest, RegisterDonorRequest

pytestmark = pytest.mark.unit


def _fake_request() -> Request:
    return Request({"type": "http", "headers": [], "client": ("127.0.0.1", 12345)})


def test_login_router_exito_y_credenciales_invalidas(db, crear_usuario):
    crear_usuario("router-auth@prueba.cl", "clave-1234", role=UserRole.DONOR)

    res = login(
        _fake_request(),
        LoginRequest(email="router-auth@prueba.cl", password="clave-1234"),
        db,
    )
    assert decode_access_token(res.access_token)["role"] == "donor"

    with pytest.raises(HTTPException) as exc:
        login(
            _fake_request(),
            LoginRequest(email="router-auth@prueba.cl", password="incorrecta"),
            db,
        )
    assert exc.value.status_code == 401


def test_register_donor_y_register_org_endpoints(db):
    token_res = register_donor_endpoint(
        RegisterDonorRequest(
            nombre="Sofía",
            apellido="Méndez",
            email="sofia@prueba.cl",
            password="clave-segura",
            confirmPassword="clave-segura",
        ),
        db,
    )
    assert decode_access_token(token_res.access_token)["role"] == "donor"

    org_res = register_org(
        OrgRegisterRequest(
            nombre="Org Router",
            tipoCentro=TipoCentro.CENTRO_ACOPIO,
            direccion="Av. O'Higgins 100",
            contactoNombre="Ana",
            email="org-router@prueba.cl",
            telefono="+56912345678",
            region="Biobío",
            password="clave-segura",
            confirmPassword="clave-segura",
        ),
        db,
    )
    assert org_res.success is True
    assert db.query(Organization).count() == 1


def test_get_me_resuelve_donante_org_con_registro_y_org_sin_registro(
    db, crear_usuario, crear_organizacion
):
    donor: User = crear_usuario("me-donor@prueba.cl", role=UserRole.DONOR)
    me_donor = get_me(donor, db)
    assert me_donor.role == "donor"
    assert me_donor.organization_id is None

    u_org_sin = crear_usuario("me-org-sin@prueba.cl", role=UserRole.ORG)
    me_sin = get_me(u_org_sin, db)
    assert me_sin.role == "org"
    assert me_sin.organization_id is None

    u_org_con = crear_usuario("me-org-con@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org_con, estado=OrganizationStatus.ACTIVA)
    me_con = get_me(u_org_con, db)
    assert me_con.role == "org"
    assert me_con.organization_id == str(org.id)

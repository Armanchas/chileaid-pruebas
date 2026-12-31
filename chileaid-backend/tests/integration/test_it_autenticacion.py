import pytest

from app.models import OrganizationStatus, UserRole

pytestmark = pytest.mark.integracion


def test_it_17_login_por_rol_y_acceso_a_rutas_protegidas(
    client, crear_usuario, crear_organizacion
):
    """IT-17: routers/auth -> auth_service + dependencies/auth <-> BD."""
    crear_usuario("donor-it17@prueba.cl", "clave-1234", role=UserRole.DONOR)
    u_org = crear_usuario("org-it17@prueba.cl", "clave-1234", role=UserRole.ORG)
    org = crear_organizacion(
        u_org, nombre="Org Auth IT", estado=OrganizationStatus.ACTIVA
    )
    crear_usuario("admin-it17@prueba.cl", "clave-1234", role=UserRole.ADMIN)

    # 1) Donor
    r_donor = client.post(
        "/auth/login", json={"email": "donor-it17@prueba.cl", "password": "clave-1234"}
    )
    assert r_donor.status_code == 200
    h_donor = {"Authorization": f"Bearer {r_donor.json()['access_token']}"}
    assert client.get("/auth/me", headers=h_donor).json()["role"] == "donor"
    assert client.get("/donations", headers=h_donor).status_code == 200

    # 2) Org (resuelve organizationId desde BD)
    r_org = client.post(
        "/auth/login", json={"email": "org-it17@prueba.cl", "password": "clave-1234"}
    )
    assert r_org.status_code == 200
    h_org = {"Authorization": f"Bearer {r_org.json()['access_token']}"}
    me_org = client.get("/auth/me", headers=h_org).json()
    assert me_org["role"] == "org"
    assert me_org["organizationId"] == str(org.id)
    assert client.get("/org/profile", headers=h_org).status_code == 200

    # 3) Admin
    r_admin = client.post(
        "/auth/login", json={"email": "admin-it17@prueba.cl", "password": "clave-1234"}
    )
    assert r_admin.status_code == 200
    h_admin = {"Authorization": f"Bearer {r_admin.json()['access_token']}"}
    assert client.get("/auth/me", headers=h_admin).json()["role"] == "admin"
    assert client.get("/admin/stats", headers=h_admin).status_code == 200


def test_it_21_errores_login_401_token_invalido_y_rol_cruzado_403(
    client, crear_usuario
):
    """IT-21: credenciales malas (401), token alterado (401) y rol cruzado (403)."""
    crear_usuario("donor-it18@prueba.cl", "clave-1234", role=UserRole.DONOR)

    r_bad_pass = client.post(
        "/auth/login", json={"email": "donor-it18@prueba.cl", "password": "incorrecta"}
    )
    assert r_bad_pass.status_code == 401
    assert r_bad_pass.json()["detail"] == "Email o contraseña incorrectos"

    r_no_user = client.post(
        "/auth/login", json={"email": "noexiste@prueba.cl", "password": "clave-1234"}
    )
    assert r_no_user.status_code == 401
    assert r_no_user.json()["detail"] == "Email o contraseña incorrectos"

    assert (
        client.get(
            "/auth/me", headers={"Authorization": "Bearer token-invalido"}
        ).status_code
        == 401
    )

    token = client.post(
        "/auth/login", json={"email": "donor-it18@prueba.cl", "password": "clave-1234"}
    ).json()["access_token"]
    h_donor = {"Authorization": f"Bearer {token}"}
    assert client.get("/admin/stats", headers=h_donor).status_code == 403

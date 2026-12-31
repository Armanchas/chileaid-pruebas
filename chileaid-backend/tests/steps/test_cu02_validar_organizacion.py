import pytest
from pytest_bdd import given, scenarios, then, when
from sqlalchemy import select

from app.models import ActivityLog, ActivityType, OrganizationStatus, UserRole

pytestmark = pytest.mark.integracion
scenarios("../features/cu02_validar_organizacion.feature")


@given("un administrador autenticado y una organización pendiente", target_fixture="contexto")
def administrador(crear_usuario, crear_organizacion, autenticar):
    crear_usuario("admin-cu02@prueba.cl", role=UserRole.ADMIN)
    org = crear_organizacion(
        crear_usuario("org-cu02@prueba.cl", role=UserRole.ORG),
        estado=OrganizationStatus.PENDIENTE,
    )
    return {"org": org, "headers": autenticar("admin-cu02@prueba.cl")}


@given("un donante autenticado y una organización pendiente", target_fixture="contexto")
def donante(crear_usuario, crear_organizacion, autenticar):
    crear_usuario("donante-cu02@prueba.cl")
    org = crear_organizacion(
        crear_usuario("org-cu02@prueba.cl", role=UserRole.ORG),
        estado=OrganizationStatus.PENDIENTE,
    )
    return {"org": org, "headers": autenticar("donante-cu02@prueba.cl")}


@given("la organización ya fue aprobada")
def ya_aprobada(client, contexto):
    respuesta = client.post(f"/admin/orgs/{contexto['org'].id}/approve", headers=contexto["headers"])
    assert respuesta.status_code == 200


@when("aprueba la organización", target_fixture="respuesta")
@when("intenta aprobar la organización", target_fixture="respuesta")
@when("intenta aprobar nuevamente la organización", target_fixture="respuesta")
def aprobar(client, contexto):
    return client.post(f"/admin/orgs/{contexto['org'].id}/approve", headers=contexto["headers"])


@then("la organización queda activa y se registra su aprobación")
def activa(db, contexto, respuesta):
    assert respuesta.status_code == 200
    db.refresh(contexto["org"])
    assert contexto["org"].estado == OrganizationStatus.ACTIVA
    eventos = db.scalars(select(ActivityLog)).all()
    assert len(eventos) == 1
    assert eventos[0].tipo == ActivityType.ORG_APROBADA
    assert eventos[0].organization_id == contexto["org"].id


@then("la aprobación se rechaza por falta de permisos y no cambia la organización")
def sin_permiso(db, contexto, respuesta):
    assert respuesta.status_code == 403
    db.refresh(contexto["org"])
    assert contexto["org"].estado == OrganizationStatus.PENDIENTE
    assert db.scalars(select(ActivityLog)).all() == []


@then("la segunda aprobación se rechaza sin duplicar el evento")
def segunda_aprobacion(db, contexto, respuesta):
    assert respuesta.status_code == 409
    db.refresh(contexto["org"])
    assert contexto["org"].estado == OrganizationStatus.ACTIVA
    assert len(db.scalars(select(ActivityLog)).all()) == 1

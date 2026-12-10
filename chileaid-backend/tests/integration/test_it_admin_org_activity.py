import uuid

import pytest
from sqlalchemy import func, select

from app.models import (
    ActivityLog,
    ActivityType,
    Organization,
    OrganizationStatus,
    UserRole,
)

pytestmark = pytest.mark.integracion


def test_it_5_admin_aprueba_y_rechaza_orgs_con_auditoria_en_activity_log(
    client, db, crear_usuario, crear_organizacion, autenticar
):
    """IT-5: routers/admin -> admin_service <-> activity_service <-> BD (organizations + activity_log)."""
    crear_usuario("admin@prueba.cl", role=UserRole.ADMIN)
    u_a = crear_usuario("org-a@prueba.cl", role=UserRole.ORG)
    u_b = crear_usuario("org-b@prueba.cl", role=UserRole.ORG)

    org_a = crear_organizacion(
        u_a, nombre="Fundación Sur", estado=OrganizationStatus.PENDIENTE
    )
    org_b = crear_organizacion(
        u_b, nombre="Agrupación Norte", estado=OrganizationStatus.PENDIENTE
    )

    headers = autenticar("admin@prueba.cl")

    resp_approve = client.post(f"/admin/orgs/{org_a.id}/approve", headers=headers)
    assert resp_approve.status_code == 200, resp_approve.text
    assert resp_approve.json() == {"success": True}

    resp_reject = client.post(
        f"/admin/orgs/{org_b.id}/reject",
        headers=headers,
        json={"motivo": "Documentación ilegible"},
    )
    assert resp_reject.status_code == 200, resp_reject.text
    assert resp_reject.json() == {"success": True}

    # Estado en BD: organizaciones actualizadas
    db.expire_all()
    org_a_db = db.get(Organization, org_a.id)
    org_b_db = db.get(Organization, org_b.id)
    assert org_a_db.estado == OrganizationStatus.ACTIVA
    assert org_b_db.estado == OrganizationStatus.RECHAZADA
    assert org_b_db.motivo_rechazo == "Documentación ilegible"

    # Efecto lateral en BD: eventos inmutables en activity_log
    logs = db.scalars(select(ActivityLog).order_by(ActivityLog.created_at)).all()
    assert len(logs) == 2
    tipos_por_org = {log.organization_id: log.tipo for log in logs}
    assert tipos_por_org[org_a.id] == ActivityType.ORG_APROBADA
    assert tipos_por_org[org_b.id] == ActivityType.ORG_RECHAZADA

    # Endpoints agregados reflejan los cambios
    resp_activity = client.get("/admin/activity", headers=headers)
    assert resp_activity.status_code == 200
    assert len(resp_activity.json()) == 2
    assert {item["tipo"] for item in resp_activity.json()} == {
        "org_aprobada",
        "org_rechazada",
    }

    resp_counts = client.get("/admin/orgs/counts", headers=headers)
    assert resp_counts.status_code == 200
    assert resp_counts.json() == {
        "todas": 2,
        "pendiente": 0,
        "activa": 1,
        "rechazada": 1,
        "inactiva": 0,
    }


def test_it_6_transicion_invalida_409_y_org_inexistente_404_sin_auditoria(
    client, db, crear_usuario, crear_organizacion, autenticar
):
    """IT-6: errores 409/404 en moderación no alteran BD ni escriben en activity_log."""
    crear_usuario("admin-err@prueba.cl", role=UserRole.ADMIN)
    u_org = crear_usuario("org-activa@prueba.cl", role=UserRole.ORG)
    org_activa = crear_organizacion(
        u_org, nombre="Org Ya Activa", estado=OrganizationStatus.ACTIVA
    )

    headers = autenticar("admin-err@prueba.cl")

    resp_409 = client.post(f"/admin/orgs/{org_activa.id}/approve", headers=headers)
    assert resp_409.status_code == 409

    resp_404 = client.post(
        f"/admin/orgs/{uuid.uuid4()}/reject",
        headers=headers,
        json={"motivo": "Prueba"},
    )
    assert resp_404.status_code == 404

    db.expire_all()
    org_db = db.get(Organization, org_activa.id)
    assert org_db.estado == OrganizationStatus.ACTIVA

    total_logs = db.scalar(select(func.count()).select_from(ActivityLog))
    assert total_logs == 0

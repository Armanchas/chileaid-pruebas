from datetime import datetime, timedelta, timezone

import pytest

from app.models import ActivityLog, ActivityType, TipoCentro, UserRole
from tests.cu01_helpers import datos_registro

pytestmark = pytest.mark.integracion

METRICAS_EN_CERO = {
    "organizacionesActivas": 0,
    "organizacionesPendientes": 0,
    "donacionesTotales": 0,
    "donacionesUltimos7Dias": 0,
    "emergenciasActivas": 0,
    "centrosOperativos": 0,
    "entregasRealizadas": 0,
}


def test_it_23_metricas_y_feed_se_derivan_de_los_flujos_reales(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    crear_emergencia,
    autenticar,
):
    """IT-23: routers/auth + routers/admin + routers/donation + routers/org -> org_service,
    admin_service, donation_service, reception_service, distribution_service -> stats_service
    y activity_service <-> BD."""
    crear_usuario("admin-it23@prueba.cl", role=UserRole.ADMIN)
    headers_admin = autenticar("admin-it23@prueba.cl")

    assert client.get("/admin/stats", headers=headers_admin).json() == METRICAS_EN_CERO
    assert client.get("/admin/activity", headers=headers_admin).json() == []

    db.add(
        ActivityLog(
            tipo=ActivityType.ORG_REGISTRADA,
            descripcion="Evento antiguo",
            created_at=datetime.now(timezone.utc) - timedelta(days=3),
        )
    )
    db.commit()

    resp_registro = client.post(
        "/auth/register/org", json=datos_registro(email="nueva-it23@prueba.cl")
    )
    assert resp_registro.status_code == 201, resp_registro.text
    pendiente_id = client.get(
        "/admin/orgs", headers=headers_admin, params={"estado": "pendiente"}
    ).json()["items"][0]["id"]
    assert client.get("/admin/stats", headers=headers_admin).json()["organizacionesPendientes"] == 1

    assert client.post(f"/admin/orgs/{pendiente_id}/approve", headers=headers_admin).status_code == 200

    feed = client.get("/admin/activity", headers=headers_admin).json()
    assert [e["tipo"] for e in feed][-1] == "org_registrada"
    assert feed[-1]["descripcion"] == "Evento antiguo"
    assert {e["tipo"] for e in feed[:-1]} == {"org_registrada", "org_aprobada"}

    org = crear_organizacion(
        crear_usuario("org-it23@prueba.cl", role=UserRole.ORG),
        nombre="Org Métricas",
        tipo_centro=TipoCentro.AMBOS,
    )
    centro = crear_centro(org, emergency_id=crear_emergencia().id)
    agua = crear_insumo()
    necesidad = crear_necesidad(centro, agua, cantidad_requerida=20)
    headers_org = autenticar("org-it23@prueba.cl")

    crear_usuario("donor-it23@prueba.cl", role=UserRole.DONOR)
    headers_donor = autenticar("donor-it23@prueba.cl")
    donaciones = []
    for cantidad in (6, 4):
        resp = client.post(
            "/donations",
            headers=headers_donor,
            json={"items": [{"needId": str(necesidad.id), "cantidad": cantidad}]},
        )
        assert resp.status_code == 201, resp.text
        donaciones.append(resp.json())

    cancelada = client.post(f"/donations/{donaciones[1]['id']}/cancel", headers=headers_donor)
    assert cancelada.status_code == 200
    confirmada = client.post(
        "/org/receptions/confirm",
        headers=headers_org,
        json={"codigo": donaciones[0]["codigoSeguimiento"]},
    )
    assert confirmada.status_code == 200, confirmada.text
    lote = client.post(
        "/org/lots",
        headers=headers_org,
        json={
            "insumoId": str(agua.id),
            "cantidad": 2,
            "tipo": "enviado_a_terreno",
            "destino": "Sector Penco",
        },
    )
    assert lote.status_code == 201, lote.text

    assert client.get("/admin/stats", headers=headers_admin).json() == {
        "organizacionesActivas": 2,
        "organizacionesPendientes": 0,
        "donacionesTotales": 1,
        "donacionesUltimos7Dias": 1,
        "emergenciasActivas": 1,
        "centrosOperativos": 1,
        "entregasRealizadas": 1,
    }
    publicas = {s["id"]: s["value"] for s in client.get("/stats").json()}
    assert publicas == {"centros": 1, "donantes": 1, "aportes": 1, "emergencias": 1}

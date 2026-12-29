import uuid
from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import (
    Center,
    DistributionLot,
    Donation,
    DonationItem,
    DonationStatus,
    Emergency,
    EmergencyStatus,
    Insumo,
    LotSalida,
    OrganizationStatus,
    TipoCentro,
    UserRole,
)

pytestmark = pytest.mark.integracion


def test_it_15_catalogo_maestro_metricas_agregadas_y_ciclo_emergencia(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_necesidad,
    autenticar,
):
    """IT-15: routers/admin + routers/stats + routers/emergency -> admin_service + stats_service + org_service <-> BD."""
    crear_usuario("admin-it15@prueba.cl", role=UserRole.ADMIN)
    u_org_act = crear_usuario("org-act15@prueba.cl", role=UserRole.ORG)
    u_org_pend = crear_usuario("org-pend15@prueba.cl", role=UserRole.ORG)
    u_donor = crear_usuario("donor-it15@prueba.cl", role=UserRole.DONOR)

    org_act = crear_organizacion(
        u_org_act,
        nombre="Org Activa Métricas",
        tipo_centro=TipoCentro.AMBOS,
        estado=OrganizationStatus.ACTIVA,
    )
    crear_organizacion(
        u_org_pend, nombre="Org Pendiente Métricas", estado=OrganizationStatus.PENDIENTE
    )
    centro = crear_centro(org_act, nombre="Centro Métricas")

    headers_admin = autenticar("admin-it15@prueba.cl")
    headers_org = autenticar("org-act15@prueba.cl")

    # 1) Catálogo maestro (CU-12): alta -> baja lógica -> reactivación conservando ID
    resp_ins = client.post(
        "/admin/catalog",
        headers=headers_admin,
        json={"nombre": "Kit Higiene", "categoria": "higiene", "unidad": "kits"},
    )
    assert resp_ins.status_code == 201, resp_ins.text
    insumo_id = resp_ins.json()["id"]

    # Visible para la organización al crear necesidades
    org_catalog_ids = [
        i["id"] for i in client.get("/org/catalog/insumos", headers=headers_org).json()
    ]
    assert insumo_id in org_catalog_ids

    # Baja lógica -> desaparece de ambos catálogos, pero la fila persiste en BD
    resp_del = client.delete(f"/admin/catalog/{insumo_id}", headers=headers_admin)
    assert resp_del.status_code == 200
    assert client.get("/admin/catalog", headers=headers_admin).json() == []
    assert db.get(Insumo, uuid.UUID(insumo_id)).activo is False

    # Reactivación con mismo nombre (case-insensitive) conserva el UUID
    resp_react = client.post(
        "/admin/catalog",
        headers=headers_admin,
        json={"nombre": "kit higiene", "categoria": "higiene", "unidad": "cajas"},
    )
    assert resp_react.status_code == 201
    assert resp_react.json()["id"] == insumo_id
    assert resp_react.json()["unidad"] == "cajas"

    # 2) Emergencia (CU-19): crear, vincular centro, luego cerrar preservando vínculo
    resp_em = client.post(
        "/admin/emergencies",
        headers=headers_admin,
        json={
            "nombre": "Aluvión Atacama",
            "tipo": "aluvion",
            "zona": "Atacama",
            "fechaInicio": "2026-09-15",
        },
    )
    assert resp_em.status_code == 201
    em_id = resp_em.json()["id"]

    centro_db = db.get(Center, centro.id)
    centro_db.emergency_id = uuid.UUID(em_id)
    db.commit()

    assert len(client.get("/emergencies").json()) == 1

    # 3) Datos operativos (1 donación recibida + 1 cancelada + 1 lote) -> métricas reales (CU-13)
    db.expire_all()
    insumo_db = db.get(Insumo, uuid.UUID(insumo_id))
    need = crear_necesidad(centro, insumo_db, cantidad_requerida=10, cantidad_recibida=5)

    don_ok = Donation(
        donor_id=u_donor.id,
        codigo_seguimiento="CA-1111AAAA",
        estado=DonationStatus.RECIBIDO,
    )
    don_ok.items = [DonationItem(need_id=need.id, cantidad=5)]
    don_cancel = Donation(
        donor_id=u_donor.id,
        codigo_seguimiento="CA-2222BBBB",
        estado=DonationStatus.CANCELADA,
    )
    don_cancel.items = [DonationItem(need_id=need.id, cantidad=2, activo=False)]
    lot = DistributionLot(
        center_id=centro.id,
        insumo_id=insumo_db.id,
        cantidad=3,
        tipo=LotSalida.ENVIADO_A_TERRENO,
        destino="Copiapó",
        fecha=date.today(),
    )
    db.add_all([don_ok, don_cancel, lot])
    db.commit()

    resp_admin_stats = client.get("/admin/stats", headers=headers_admin)
    assert resp_admin_stats.status_code == 200
    assert resp_admin_stats.json() == {
        "organizacionesActivas": 1,
        "organizacionesPendientes": 1,
        "donacionesTotales": 1,  # excluye la cancelada
        "donacionesUltimos7Dias": 1,
        "emergenciasActivas": 1,
        "centrosOperativos": 1,
        "entregasRealizadas": 1,
    }

    resp_pub_stats = client.get("/stats")
    assert resp_pub_stats.status_code == 200
    por_id = {s["id"]: s["value"] for s in resp_pub_stats.json()}
    assert por_id == {"centros": 1, "donantes": 1, "aportes": 1, "emergencias": 1}

    # Cerrar emergencia -> sale de /emergencies y /admin/stats baja a 0 activas, pero centro conserva histórico
    resp_close = client.post(f"/admin/emergencies/{em_id}/close", headers=headers_admin)
    assert resp_close.status_code == 200
    assert resp_close.json()["estado"] == "cerrada"
    assert client.get("/emergencies").json() == []
    assert client.get("/admin/stats", headers=headers_admin).json()["emergenciasActivas"] == 0

    db.expire_all()
    assert db.get(Emergency, uuid.UUID(em_id)).estado == EmergencyStatus.CERRADA
    assert db.get(Center, centro.id).emergency_id == uuid.UUID(em_id)


def test_it_16_errores_catalogo_en_uso_duplicado_emergencia_y_rbacs(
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
    """IT-16: errores 409/404/403 en catálogo, cierre de emergencia y autorización admin."""
    crear_usuario("admin-it16@prueba.cl", role=UserRole.ADMIN)
    u_org = crear_usuario("org-it16@prueba.cl", role=UserRole.ORG)
    crear_usuario("donor-it16@prueba.cl", role=UserRole.DONOR)

    org = crear_organizacion(u_org, nombre="Org Catálogo")
    centro = crear_centro(org, nombre="Centro Catálogo")
    insumo = crear_insumo(nombre="Linternas", unidad="unidades")
    crear_necesidad(centro, insumo, cantidad_requerida=10)
    em_cerrada = crear_emergencia(estado=EmergencyStatus.CERRADA)

    headers_admin = autenticar("admin-it16@prueba.cl")
    headers_donor = autenticar("donor-it16@prueba.cl")

    # 1) Rol sin permiso en endpoints admin -> 403
    assert client.get("/admin/stats", headers=headers_donor).status_code == 403
    assert (
        client.post(
            "/admin/catalog",
            headers=headers_donor,
            json={"nombre": "Otro", "categoria": "otros", "unidad": "u"},
        ).status_code
        == 403
    )

    # 2) Duplicar insumo activo (case-insensitive) -> 409
    resp_dup = client.post(
        "/admin/catalog",
        headers=headers_admin,
        json={"nombre": "LINTERNAS", "categoria": "otros", "unidad": "unidades"},
    )
    assert resp_dup.status_code == 409

    # 3) Baja lógica de insumo usado por una Need activa -> 409 (sigue activo en BD)
    resp_en_uso = client.delete(
        f"/admin/catalog/{insumo.id}", headers=headers_admin
    )
    assert resp_en_uso.status_code == 409

    # 4) Baja de insumo inexistente -> 404; cerrar emergencia cerrada -> 409 / inexistente -> 404
    assert client.delete(f"/admin/catalog/{uuid.uuid4()}", headers=headers_admin).status_code == 404
    assert client.post(f"/admin/emergencies/{em_cerrada.id}/close", headers=headers_admin).status_code == 409
    assert client.post(f"/admin/emergencies/{uuid.uuid4()}/close", headers=headers_admin).status_code == 404

    db.expire_all()
    assert db.get(Insumo, insumo.id).activo is True
    assert db.scalar(select(func.count()).select_from(Insumo)) == 1

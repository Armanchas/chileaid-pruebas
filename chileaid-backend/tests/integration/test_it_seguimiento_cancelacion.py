import uuid

import pytest

from app.models import (
    Donation,
    DonationItem,
    DonationStatus,
    MotivoCancelacion,
    Need,
    NeedStatus,
    UserRole,
)

pytestmark = pytest.mark.integracion


def test_it_13_seguimiento_paginado_y_cancelacion_reabre_necesidad(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    """IT-13: routers/donation + routers/org -> donation_service <-> reception_service + center_service <-> BD."""
    u_org = crear_usuario("org-it13@prueba.cl", role=UserRole.ORG)
    u_donor = crear_usuario("donor-it13@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(u_org, nombre="Org Seguimiento")
    centro = crear_centro(org, nombre="Centro Seguimiento")
    insumo = crear_insumo(nombre="Leche en polvo", unidad="tarros")
    need = crear_necesidad(centro, insumo, cantidad_requerida=8)

    headers_org = autenticar("org-it13@prueba.cl")
    headers_donor = autenticar("donor-it13@prueba.cl")

    # 1) Comprometer el 100% -> Need pasa a completada
    resp_don = client.post(
        "/donations",
        headers=headers_donor,
        json={"items": [{"needId": str(need.id), "cantidad": 8}]},
    )
    assert resp_don.status_code == 201
    don_id = resp_don.json()["id"]
    codigo = resp_don.json()["codigoSeguimiento"]

    db.expire_all()
    assert db.get(Need, need.id).estado == NeedStatus.COMPLETADA
    assert client.get(f"/centers/{centro.id}/needs").json() == []

    # 2) Seguimiento paginado del donante (CU-06) y pendiente en recepción org
    resp_track = client.get("/donations?limit=10&offset=0", headers=headers_donor)
    assert resp_track.status_code == 200
    page = resp_track.json()
    assert page["total"] == 1
    assert page["items"][0]["codigoSeguimiento"] == codigo
    assert page["items"][0]["estado"] == "pendiente"
    assert page["items"][0]["items"][0]["insumoNombre"] == "Leche en polvo"
    assert page["items"][0]["items"][0]["activo"] is True

    assert len(client.get("/org/receptions/pending", headers=headers_org).json()) == 1

    # 3) Cancelar aporte pendiente (CU-18) -> revierte cupo y reabre necesidad
    resp_cancel = client.post(
        f"/donations/{don_id}/cancel", headers=headers_donor
    )
    assert resp_cancel.status_code == 200, resp_cancel.text
    canceled = resp_cancel.json()
    assert canceled["estado"] == "cancelada"
    assert canceled["items"][0]["activo"] is False
    assert canceled["items"][0]["motivoCancelacion"] == "donante"

    # Efectos laterales en BD y en otros módulos
    db.expire_all()
    need_db = db.get(Need, need.id)
    don_db = db.get(Donation, uuid.UUID(don_id))
    item_db = db.query(DonationItem).filter_by(donation_id=don_db.id).one()
    assert don_db.estado == DonationStatus.CANCELADA
    assert item_db.activo is False
    assert item_db.motivo_cancelacion == MotivoCancelacion.DONANTE
    assert need_db.cantidad_comprometida == 0
    assert need_db.estado == NeedStatus.ACTIVA

    assert client.get("/org/receptions/pending", headers=headers_org).json() == []
    assert len(client.get(f"/centers/{centro.id}/needs").json()) == 1


def test_it_14_errores_cancelacion_ajena_404_y_doble_cancelacion_409(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    """IT-14: cancelar donación ajena (404) o ya cancelada (409) preserva integridad."""
    u_org = crear_usuario("org-it14@prueba.cl", role=UserRole.ORG)
    crear_usuario("donor-a@prueba.cl", role=UserRole.DONOR)
    crear_usuario("donor-b@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(u_org, nombre="Org Error Cancel")
    centro = crear_centro(org, nombre="Centro Error Cancel")
    insumo = crear_insumo(nombre="Arroz", unidad="kg")
    need = crear_necesidad(centro, insumo, cantidad_requerida=10)

    headers_a = autenticar("donor-a@prueba.cl")
    headers_b = autenticar("donor-b@prueba.cl")

    resp_don = client.post(
        "/donations",
        headers=headers_a,
        json={"items": [{"needId": str(need.id), "cantidad": 4}]},
    )
    assert resp_don.status_code == 201
    don_id = resp_don.json()["id"]

    # 1) Donante B intenta cancelar donación del Donante A -> 404
    resp_ajena = client.post(f"/donations/{don_id}/cancel", headers=headers_b)
    assert resp_ajena.status_code == 404

    db.expire_all()
    assert db.get(Donation, uuid.UUID(don_id)).estado == DonationStatus.PENDIENTE
    assert db.get(Need, need.id).cantidad_comprometida == 4

    # 2) Donante A cancela una vez (200) y reintenta segunda cancelación (409)
    assert client.post(f"/donations/{don_id}/cancel", headers=headers_a).status_code == 200
    assert client.post(f"/donations/{don_id}/cancel", headers=headers_a).status_code == 409

    db.expire_all()
    assert db.get(Donation, uuid.UUID(don_id)).estado == DonationStatus.CANCELADA
    assert db.get(Need, need.id).cantidad_comprometida == 0

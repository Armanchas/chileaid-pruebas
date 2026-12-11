import pytest
from sqlalchemy import func, select

from app.models import (
    DistributionLot,
    Donation,
    DonationItem,
    DonationStatus,
    LotSalida,
    Need,
    NeedStatus,
    TipoCentro,
    UserRole,
)

pytestmark = pytest.mark.integracion


def test_it_7_ciclo_completo_donacion_recepcion_y_lote_distribucion(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    """IT-7: donation_service <-> reception_service <-> distribution_service <-> BD."""
    u_org = crear_usuario("org-ciclo@prueba.cl", role=UserRole.ORG)
    u_donor = crear_usuario("donante-ciclo@prueba.cl", role=UserRole.DONOR)

    org = crear_organizacion(
        u_org, nombre="Cruz Roja Local", tipo_centro=TipoCentro.AMBOS
    )
    centro = crear_centro(org, nombre="Centro Penco")
    insumo = crear_insumo(nombre="Agua embotellada", unidad="litros")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10)

    headers_donor = autenticar("donante-ciclo@prueba.cl")
    headers_org = autenticar("org-ciclo@prueba.cl")

    # 1) Donante compromete el 100% -> Need pasa a COMPLETADA
    resp_don = client.post(
        "/donations",
        headers=headers_donor,
        json={"items": [{"needId": str(necesidad.id), "cantidad": 10}]},
    )
    assert resp_don.status_code == 201, resp_don.text
    don_data = resp_don.json()
    codigo = don_data["codigoSeguimiento"]
    assert codigo.startswith("CA-")
    assert don_data["estado"] == "pendiente"

    db.expire_all()
    need_db = db.get(Need, necesidad.id)
    assert need_db.cantidad_comprometida == 10
    assert need_db.estado == NeedStatus.COMPLETADA

    # 2) Org lista pendientes y confirma recepción por código -> suma cantidad_recibida
    resp_pending = client.get("/org/receptions/pending", headers=headers_org)
    assert resp_pending.status_code == 200
    assert len(resp_pending.json()) == 1
    assert resp_pending.json()[0]["codigoSeguimiento"] == codigo

    resp_confirm = client.post(
        "/org/receptions/confirm",
        headers=headers_org,
        json={"codigo": codigo},
    )
    assert resp_confirm.status_code == 200, resp_confirm.text
    assert resp_confirm.json() == {
        "success": True,
        "codigoSeguimiento": codigo,
        "estado": "recibido",
    }

    db.expire_all()
    don_db = db.scalar(select(Donation).where(Donation.codigo_seguimiento == codigo))
    need_db = db.get(Need, necesidad.id)
    assert don_db.estado == DonationStatus.RECIBIDO
    assert don_db.confirmado_at is not None
    assert need_db.cantidad_recibida == 10

    # 3) Stock inicial = 10 -> crear lote de 4 -> stock restante = 6
    resp_stock_1 = client.get("/org/stock", headers=headers_org)
    assert resp_stock_1.status_code == 200
    assert resp_stock_1.json()[0]["cantidadDisponible"] == 10

    resp_lot = client.post(
        "/org/lots",
        headers=headers_org,
        json={
            "insumoId": str(insumo.id),
            "cantidad": 4,
            "tipo": LotSalida.ENVIADO_A_TERRENO.value,
            "destino": "Sector Penco",
        },
    )
    assert resp_lot.status_code == 201, resp_lot.text
    assert resp_lot.json()["cantidad"] == 4
    assert resp_lot.json()["destino"] == "Sector Penco"

    lots_db = db.scalars(
        select(DistributionLot).where(DistributionLot.center_id == centro.id)
    ).all()
    assert len(lots_db) == 1
    assert lots_db[0].cantidad == 4

    resp_stock_2 = client.get("/org/stock", headers=headers_org)
    assert resp_stock_2.status_code == 200
    assert resp_stock_2.json()[0]["cantidadDisponible"] == 6


def test_it_8_bloqueo_sobrestock_422_cancelacion_recibida_409_y_stock_insuficiente_422(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    """IT-8: caminos de error en donación, cancelación y despacho dejan la BD íntegra."""
    u_org = crear_usuario("org-errciclo@prueba.cl", role=UserRole.ORG)
    u_donor = crear_usuario("donante-errciclo@prueba.cl", role=UserRole.DONOR)

    org = crear_organizacion(
        u_org, nombre="Org Stock Error", tipo_centro=TipoCentro.AMBOS
    )
    centro = crear_centro(org, nombre="Centro Error")
    insumo = crear_insumo(nombre="Frazadas", unidad="unidades")
    necesidad = crear_necesidad(
        centro,
        insumo,
        cantidad_requerida=5,
        cantidad_comprometida=3,
        cantidad_recibida=3,
    )

    don_recibida = Donation(
        donor_id=u_donor.id,
        codigo_seguimiento="CA-DEADBEEF",
        estado=DonationStatus.RECIBIDO,
    )
    don_recibida.items = [DonationItem(need_id=necesidad.id, cantidad=3)]
    db.add(don_recibida)
    db.commit()
    db.refresh(don_recibida)

    headers_donor = autenticar("donante-errciclo@prueba.cl")
    headers_org = autenticar("org-errciclo@prueba.cl")

    # 1) Sobrestock (disponible 2, pide 3) -> 422
    resp_sobrestock = client.post(
        "/donations",
        headers=headers_donor,
        json={"items": [{"needId": str(necesidad.id), "cantidad": 3}]},
    )
    assert resp_sobrestock.status_code == 422

    # 2) Cancelar donación ya recibida -> 409
    resp_cancel = client.post(
        f"/donations/{don_recibida.id}/cancel",
        headers=headers_donor,
    )
    assert resp_cancel.status_code == 409

    # 3) Despachar más que el stock disponible (disponible 3, pide 4) -> 422
    resp_lot_err = client.post(
        "/org/lots",
        headers=headers_org,
        json={
            "insumoId": str(insumo.id),
            "cantidad": 4,
            "tipo": LotSalida.ENVIADO_A_TERRENO.value,
            "destino": "Albergue Central",
        },
    )
    assert resp_lot_err.status_code == 422
    assert "Stock insuficiente" in resp_lot_err.json()["detail"]

    # BD sin mutaciones indebidas
    db.expire_all()
    need_db = db.get(Need, necesidad.id)
    don_db = db.get(Donation, don_recibida.id)
    assert need_db.cantidad_comprometida == 3
    assert don_db.estado == DonationStatus.RECIBIDO
    assert db.scalar(select(func.count()).select_from(Donation)) == 1
    assert db.scalar(select(func.count()).select_from(DistributionLot)) == 0

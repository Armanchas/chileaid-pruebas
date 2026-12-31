from datetime import datetime, timedelta, timezone

import pytest

from app.models import (
    Donation,
    DonationItem,
    DonationStatus,
    OrganizationStatus,
    UserRole,
)
from app.services.donation_service import get_donations_for_donor

pytestmark = pytest.mark.unit


def test_get_donations_for_donor_vacio(db, crear_usuario):
    donante = crear_usuario("sin-donaciones@prueba.cl", role=UserRole.DONOR)

    items, total = get_donations_for_donor(db, donante.id)

    assert items == []
    assert total == 0


def test_get_donations_for_donor_ordena_pagina_y_aisla(
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
):
    u_org = crear_usuario("org-u06@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(
        u_org, nombre="Org U06", estado=OrganizationStatus.ACTIVA
    )
    centro = crear_centro(org, nombre="Centro U06")
    insumo = crear_insumo(nombre="Agua U06", unidad="litros")
    need = crear_necesidad(centro, insumo, cantidad_requerida=20)

    donante = crear_usuario("donor-u06@prueba.cl", role=UserRole.DONOR)
    ajeno = crear_usuario("ajeno-u06@prueba.cl", role=UserRole.DONOR)

    ahora = datetime.now(timezone.utc)
    d1 = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-UNIT0001",
        estado=DonationStatus.RECIBIDO,
        created_at=ahora - timedelta(hours=3),
        confirmado_at=ahora - timedelta(hours=2),
    )
    d1.items = [DonationItem(need_id=need.id, cantidad=4)]

    d2 = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-UNIT0002",
        estado=DonationStatus.PENDIENTE,
        created_at=ahora,
    )
    d2.items = [DonationItem(need_id=need.id, cantidad=2)]

    d_ajena = Donation(
        donor_id=ajeno.id,
        codigo_seguimiento="CA-AJENA001",
        estado=DonationStatus.PENDIENTE,
    )
    d_ajena.items = [DonationItem(need_id=need.id, cantidad=1)]

    db.add_all([d1, d2, d_ajena])
    db.commit()

    primera, total = get_donations_for_donor(db, donante.id, limit=1, offset=0)
    assert total == 2
    assert len(primera) == 1
    assert primera[0].codigo_seguimiento == "CA-UNIT0002"
    assert primera[0].confirmado_at is None
    assert primera[0].items[0].insumo_nombre == "Agua U06"
    assert primera[0].items[0].centro_nombre == "Centro U06"
    assert primera[0].items[0].organizacion_nombre == "Org U06"

    segunda, total2 = get_donations_for_donor(db, donante.id, limit=1, offset=1)
    assert total2 == 2
    assert segunda[0].codigo_seguimiento == "CA-UNIT0001"
    assert segunda[0].confirmado_at is not None

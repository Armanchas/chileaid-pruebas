import uuid

import pytest
from fastapi import HTTPException

from app.models import (
    Donation,
    DonationItem,
    DonationStatus,
    MotivoCancelacion,
    Need,
    NeedStatus,
    OrganizationStatus,
    UserRole,
)
from app.services.donation_service import cancel_donation

pytestmark = pytest.mark.unit


def test_cancel_donation_reabre_need_y_omite_items_inactivos(
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
):
    u_org = crear_usuario("org-u18@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org, estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(org)
    agua = crear_insumo(nombre="Agua U18", unidad="litros")
    arroz = crear_insumo(nombre="Arroz U18", unidad="kg")
    need_agua = crear_necesidad(
        centro,
        agua,
        cantidad_requerida=5,
        cantidad_comprometida=5,
        estado=NeedStatus.COMPLETADA,
    )
    need_arroz = crear_necesidad(
        centro,
        arroz,
        cantidad_requerida=10,
        cantidad_comprometida=0,
        estado=NeedStatus.CERRADA,
    )

    donante = crear_usuario("donor-u18@prueba.cl", role=UserRole.DONOR)
    donacion = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-CANC1801",
        estado=DonationStatus.PENDIENTE,
    )
    donacion.items = [
        DonationItem(need_id=need_agua.id, cantidad=5, activo=True),
        DonationItem(
            need_id=need_arroz.id,
            cantidad=3,
            activo=False,
            motivo_cancelacion=MotivoCancelacion.CIERRE_NECESIDAD,
        ),
    ]
    db.add(donacion)
    db.commit()

    dto = cancel_donation(db, donante.id, donacion.id)

    assert dto.estado == "cancelada"
    assert dto.items[0].activo is False
    assert dto.items[0].motivo_cancelacion == "donante"
    assert dto.items[1].motivo_cancelacion == "cierre_necesidad"

    need_db = db.get(Need, need_agua.id)
    assert need_db.cantidad_comprometida == 0
    assert need_db.estado == NeedStatus.ACTIVA


def test_cancel_donation_404_inexistente_o_ajena(db, crear_usuario):
    dueno = crear_usuario("dueno-u18@prueba.cl", role=UserRole.DONOR)
    ajeno = crear_usuario("ajeno-u18@prueba.cl", role=UserRole.DONOR)
    donacion = Donation(
        donor_id=dueno.id,
        codigo_seguimiento="CA-AJENA18",
        estado=DonationStatus.PENDIENTE,
    )
    db.add(donacion)
    db.commit()

    with pytest.raises(HTTPException) as exc_missing:
        cancel_donation(db, dueno.id, uuid.uuid4())
    assert exc_missing.value.status_code == 404

    with pytest.raises(HTTPException) as exc_other:
        cancel_donation(db, ajeno.id, donacion.id)
    assert exc_other.value.status_code == 404


def test_cancel_donation_409_recibida_o_ya_cancelada(db, crear_usuario):
    donante = crear_usuario("donor-409@prueba.cl", role=UserRole.DONOR)
    recibida = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-REC409",
        estado=DonationStatus.RECIBIDO,
    )
    cancelada = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-CAN409",
        estado=DonationStatus.CANCELADA,
    )
    db.add_all([recibida, cancelada])
    db.commit()

    with pytest.raises(HTTPException) as exc_rec:
        cancel_donation(db, donante.id, recibida.id)
    assert exc_rec.value.status_code == 409

    with pytest.raises(HTTPException) as exc_can:
        cancel_donation(db, donante.id, cancelada.id)
    assert exc_can.value.status_code == 409

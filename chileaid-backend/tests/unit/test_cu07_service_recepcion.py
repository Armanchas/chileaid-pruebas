import pytest
from fastapi import HTTPException
from sqlalchemy.orm.exc import StaleDataError

from app.models import Donation, DonationItem, DonationStatus, UserRole
from app.services import reception_service

pytestmark = pytest.mark.unit


def _crear_donacion_pendiente(db, donor_id, need, cantidad, codigo):
    need.cantidad_comprometida += cantidad
    db.add(need)
    db.commit()

    donacion = Donation(
        donor_id=donor_id,
        codigo_seguimiento=codigo,
        estado=DonationStatus.PENDIENTE,
    )
    donacion.items = [DonationItem(need_id=need.id, cantidad=cantidad, activo=True)]
    db.add(donacion)
    db.commit()
    return donacion


def test_conflicto_concurrencia_al_confirmar_responde_409(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad, monkeypatch
):
    usuario_org = crear_usuario("org-cu07@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-cu07@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org CU07")
    centro = crear_centro(org, nombre="Centro CU07")
    insumo = crear_insumo(nombre="Agua CU07")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion_pendiente(db, donante.id, necesidad, 3, "CA-CU07-0001")

    def commit_con_conflicto():
        raise StaleDataError("conflicto simulado")

    monkeypatch.setattr(db, "commit", commit_con_conflicto)

    with pytest.raises(HTTPException) as error:
        reception_service.confirm_reception(db, org.id, "CA-CU07-0001")

    assert error.value.status_code == 409

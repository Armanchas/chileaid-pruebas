import pytest
from fastapi import HTTPException

from app.models import (
    Donation,
    DonationItem,
    DonationStatus,
    MotivoCancelacion,
    Need,
    NeedStatus,
    UserRole,
)
from app.schemas.org import NeedCreateDTO, NeedUpdateDTO
from app.services.org_service import (
    close_need,
    create_need,
    update_need,
    validate_need_update,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def centro(crear_usuario, crear_organizacion, crear_centro):
    usuario = crear_usuario("org-cu03@prueba.cl", role=UserRole.ORG)
    return crear_centro(crear_organizacion(usuario))


def test_validate_need_update_acepta_meta_igual_a_lo_comprometido():
    necesidad = Need(estado=NeedStatus.ACTIVA, cantidad_comprometida=200)

    validate_need_update(necesidad, 200)


def test_validate_need_update_rechaza_meta_bajo_lo_comprometido():
    necesidad = Need(estado=NeedStatus.ACTIVA, cantidad_comprometida=200)

    with pytest.raises(HTTPException) as exc:
        validate_need_update(necesidad, 199)

    assert exc.value.status_code == 422
    assert "(200)" in exc.value.detail


@pytest.mark.parametrize("estado", [NeedStatus.COMPLETADA, NeedStatus.CERRADA])
def test_validate_need_update_rechaza_necesidad_no_activa(estado):
    necesidad = Need(estado=estado, cantidad_comprometida=0)

    with pytest.raises(HTTPException) as exc:
        validate_need_update(necesidad, 50)

    assert exc.value.status_code == 409


def test_create_need_nace_activa_sin_compromisos(db, centro, crear_insumo):
    insumo = crear_insumo("Pañales", unidad="paquetes")

    dto = create_need(
        db,
        centro,
        insumo,
        NeedCreateDTO(insumoId=insumo.id, cantidadRequerida=200, urgencia="alta"),
    )

    assert dto.estado == "activa"
    assert dto.cantidad_requerida == 200
    assert dto.cantidad_comprometida == 0
    assert dto.cantidad_recibida == 0
    assert dto.cobertura == 0


def test_create_need_rechaza_insumo_con_necesidad_activa(
    db, centro, crear_insumo, crear_necesidad
):
    insumo = crear_insumo()
    crear_necesidad(centro, insumo, estado=NeedStatus.ACTIVA)

    with pytest.raises(HTTPException) as exc:
        create_need(
            db,
            centro,
            insumo,
            NeedCreateDTO(insumoId=insumo.id, cantidadRequerida=100, urgencia="media"),
        )

    assert exc.value.status_code == 409


def test_create_need_permite_insumo_con_necesidad_cerrada(
    db, centro, crear_insumo, crear_necesidad
):
    insumo = crear_insumo()
    crear_necesidad(centro, insumo, estado=NeedStatus.CERRADA)

    dto = create_need(
        db,
        centro,
        insumo,
        NeedCreateDTO(insumoId=insumo.id, cantidadRequerida=100, urgencia="media"),
    )

    assert dto.estado == "activa"


def test_update_need_en_el_limite_de_lo_comprometido(
    db, centro, crear_insumo, crear_necesidad
):
    necesidad = crear_necesidad(
        centro, crear_insumo(), cantidad_requerida=500, cantidad_comprometida=200
    )

    dto = update_need(
        db, necesidad, NeedUpdateDTO(cantidadRequerida=200, urgencia="media")
    )
    assert dto.cantidad_requerida == 200
    assert dto.cobertura == 100
    assert dto.estado == "activa"
    assert dto.urgencia == "media"

    with pytest.raises(HTTPException) as exc:
        update_need(db, necesidad, NeedUpdateDTO(cantidadRequerida=199, urgencia="media"))
    assert exc.value.status_code == 422

    db.expire_all()
    assert db.get(Need, necesidad.id).cantidad_requerida == 200


def test_close_need_cancela_aportes_pendientes(
    db, centro, crear_usuario, crear_insumo, crear_necesidad
):
    donante = crear_usuario("donante-cu03@prueba.cl")
    necesidad = crear_necesidad(
        centro, crear_insumo(), cantidad_requerida=100, cantidad_comprometida=30
    )
    donacion = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-CU030001",
        estado=DonationStatus.PENDIENTE,
        items=[DonationItem(need_id=necesidad.id, cantidad=30)],
    )
    db.add(donacion)
    db.commit()

    dto = close_need(db, necesidad)

    assert dto.estado == "cerrada"
    assert dto.cantidad_comprometida == 0
    db.expire_all()
    item = db.get(Donation, donacion.id).items[0]
    assert item.activo is False
    assert item.motivo_cancelacion == MotivoCancelacion.CIERRE_NECESIDAD
    assert db.get(Donation, donacion.id).estado == DonationStatus.CANCELADA


def test_close_need_rechaza_necesidad_no_activa(
    db, centro, crear_insumo, crear_necesidad
):
    necesidad = crear_necesidad(centro, crear_insumo(), estado=NeedStatus.CERRADA)

    with pytest.raises(HTTPException) as exc:
        close_need(db, necesidad)

    assert exc.value.status_code == 409

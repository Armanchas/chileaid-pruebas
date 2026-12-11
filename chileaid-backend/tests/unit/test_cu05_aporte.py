import re
import uuid
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm.exc import StaleDataError

from app.models import Center, Donation, DonationItem, NeedStatus
from app.schemas.donation import CreateDonationRequest
from app.services import donation_service as servicio
from tests.cu05_helpers import preparar_aporte

pytestmark = pytest.mark.unit


@pytest.fixture
def aporte(db, crear_usuario, crear_organizacion):
    return preparar_aporte(db, crear_usuario, crear_organizacion)


def solicitud(*items):
    return CreateDonationRequest(items=[
        {"needId": str(necesidad.id), "cantidad": cantidad}
        for necesidad, cantidad in items
    ])


@pytest.mark.parametrize("requerida,comprometida,esperado", [
    (500, 200, 300), (500, 500, 0), (500, 0, 500), (0, 0, 0),
])
def test_cupo_disponible(requerida, comprometida, esperado):
    assert servicio.calcular_cupo_disponible(requerida, comprometida) == esperado


def test_aporte_pendiente_reserva_dos_necesidades(db, aporte):
    donante, (agua, arroz) = aporte

    resultado = servicio.create_donation(db, donante.id, solicitud((agua, 50), (arroz, 20)))

    assert resultado.estado == "pendiente"
    assert re.fullmatch(r"CA-[A-F0-9]{8}", resultado.codigo_seguimiento)
    assert resultado.confirmado_at is None
    assert [(item.need_id, item.cantidad) for item in resultado.items] == [
        (str(agua.id), 50), (str(arroz.id), 20)
    ]
    assert all(item.activo for item in resultado.items)
    assert agua.cantidad_comprometida == 250
    assert arroz.cantidad_comprometida == 20
    assert agua.cantidad_recibida == arroz.cantidad_recibida == 0
    assert agua.estado == arroz.estado == NeedStatus.ACTIVA
    donacion = db.scalar(select(Donation))
    assert donacion.donor_id == donante.id
    assert len(donacion.items) == 2


def test_superar_restante_no_registra_aporte(db, aporte):
    donante, (agua, _) = aporte

    with pytest.raises(HTTPException) as error:
        servicio.create_donation(db, donante.id, solicitud((agua, 301)))

    assert error.value.status_code == 422
    assert str(agua.id) in error.value.detail
    assert "disponible 300" in error.value.detail
    assert agua.cantidad_comprometida == 200
    assert db.scalar(select(func.count()).select_from(Donation)) == 0
    assert db.scalar(select(func.count()).select_from(DonationItem)) == 0


def test_igual_al_restante_completa_la_necesidad(db, aporte):
    donante, (agua, _) = aporte

    servicio.create_donation(db, donante.id, solicitud((agua, 300)))

    assert agua.cantidad_comprometida == agua.cantidad_requerida == 500
    assert agua.estado == NeedStatus.COMPLETADA
    assert agua.cantidad_recibida == 0


@pytest.mark.parametrize("cantidad", [0, -1, 1.5])
def test_cantidades_invalidas(cantidad):
    with pytest.raises(ValidationError):
        CreateDonationRequest(items=[{"needId": str(uuid.uuid4()), "cantidad": cantidad}])


def test_aporte_sin_items():
    with pytest.raises(ValidationError):
        CreateDonationRequest(items=[])


@pytest.mark.parametrize("cantidades,aceptado", [((100, 200), True), ((150, 151), False)])
def test_items_repetidos_validan_la_suma(db, aporte, cantidades, aceptado):
    donante, (agua, _) = aporte
    datos = solicitud(*((agua, cantidad) for cantidad in cantidades))

    if aceptado:
        resultado = servicio.create_donation(db, donante.id, datos)
        assert len(resultado.items) == 1
        assert resultado.items[0].cantidad == 300
        assert agua.cantidad_comprometida == 500
        assert agua.estado == NeedStatus.COMPLETADA
    else:
        with pytest.raises(HTTPException) as error:
            servicio.create_donation(db, donante.id, datos)
        assert error.value.status_code == 422
        assert agua.cantidad_comprometida == 200
        assert db.scalar(select(func.count()).select_from(Donation)) == 0


@pytest.mark.parametrize("estado", [NeedStatus.CERRADA, NeedStatus.COMPLETADA])
def test_no_acepta_necesidad_inactiva(db, aporte, estado):
    donante, (agua, _) = aporte
    agua.estado = estado
    db.commit()

    with pytest.raises(HTTPException) as error:
        servicio.create_donation(db, donante.id, solicitud((agua, 1)))

    assert error.value.status_code == 422
    assert agua.cantidad_comprometida == 200
    assert db.scalar(select(func.count()).select_from(Donation)) == 0


def test_necesidad_inexistente_no_reserva_otros_items(db, aporte):
    donante, (agua, _) = aporte
    datos = solicitud((agua, 50))
    datos.items.append(CreateDonationRequest(items=[
        {"needId": str(uuid.uuid4()), "cantidad": 1}
    ]).items[0])

    with pytest.raises(HTTPException) as error:
        servicio.create_donation(db, donante.id, datos)

    assert error.value.status_code == 404
    assert agua.cantidad_comprometida == 200
    assert db.scalar(select(func.count()).select_from(Donation)) == 0


def test_error_en_segundo_item_revierte_el_primero(db, aporte):
    donante, (agua, arroz) = aporte

    with pytest.raises(HTTPException) as error:
        servicio.create_donation(db, donante.id, solicitud((agua, 300), (arroz, 101)))

    assert error.value.status_code == 422
    assert agua.cantidad_comprometida == 200
    assert agua.estado == NeedStatus.ACTIVA
    assert arroz.cantidad_comprometida == 0
    assert db.scalar(select(func.count()).select_from(DonationItem)) == 0


def test_rechaza_necesidades_de_centros_distintos(db, aporte):
    donante, (agua, arroz) = aporte
    otro = Center(
        organization_id=agua.center.organization_id,
        nombre="Otro centro",
        zona="Biobío",
        direccion="Otra dirección",
        latitud=-37,
        longitud=-72,
    )
    arroz.center = otro
    db.commit()

    with pytest.raises(HTTPException) as error:
        servicio.create_donation(db, donante.id, solicitud((agua, 50), (arroz, 20)))

    assert error.value.status_code == 422
    assert error.value.detail["needId"] == str(arroz.id)
    assert agua.cantidad_comprometida == 200
    assert arroz.cantidad_comprometida == 0
    assert db.scalar(select(func.count()).select_from(Donation)) == 0


def test_codigo_reintenta_una_colision(db, aporte, monkeypatch):
    donante, (agua, _) = aporte
    codigos = iter(["CA-12345678", "CA-12345678", "CA-ABCDEF01"])
    monkeypatch.setattr(servicio, "_generate_code", lambda: next(codigos))

    primero = servicio.create_donation(db, donante.id, solicitud((agua, 10)))
    segundo = servicio.create_donation(db, donante.id, solicitud((agua, 10)))

    assert primero.codigo_seguimiento == "CA-12345678"
    assert segundo.codigo_seguimiento == "CA-ABCDEF01"


def test_codigo_agotado_no_es_duplicado(monkeypatch):
    db = Mock()
    db.scalar.return_value = uuid.uuid4()
    monkeypatch.setattr(servicio, "_generate_code", lambda: "CA-12345678")

    with pytest.raises(RuntimeError, match="código de seguimiento único"):
        servicio._generate_unique_code(db)

    assert db.scalar.call_count == servicio._MAX_CODE_ATTEMPTS


def test_error_generando_codigo_revierte_la_reserva(db, aporte, monkeypatch):
    donante, (agua, _) = aporte
    generar = Mock(side_effect=RuntimeError("No se pudo generar el código"))
    monkeypatch.setattr(servicio, "_generate_unique_code", generar)

    with pytest.raises(RuntimeError, match="No se pudo generar el código"):
        servicio.create_donation(db, donante.id, solicitud((agua, 300)))

    assert agua.cantidad_comprometida == 200
    assert agua.estado == NeedStatus.ACTIVA
    assert db.scalar(select(func.count()).select_from(Donation)) == 0


def test_conflicto_optimista_reintenta(db, aporte, monkeypatch):
    donante, (agua, _) = aporte
    original = servicio._commit_donation
    intentos = []

    def confirmar(*args):
        intentos.append(1)
        if len(intentos) == 1:
            raise StaleDataError("Conflicto simulado")
        return original(*args)

    monkeypatch.setattr(servicio, "_commit_donation", confirmar)
    servicio.create_donation(db, donante.id, solicitud((agua, 50)))

    assert len(intentos) == 2
    assert agua.cantidad_comprometida == 250
    assert db.scalar(select(func.count()).select_from(Donation)) == 1


def test_conflictos_persistentes_responden_409(monkeypatch):
    db = Mock()
    confirmar = Mock(side_effect=StaleDataError("Conflicto simulado"))
    monkeypatch.setattr(servicio, "_commit_donation", confirmar)
    datos = CreateDonationRequest(items=[{"needId": str(uuid.uuid4()), "cantidad": 1}])

    with pytest.raises(HTTPException) as error:
        servicio.create_donation(db, uuid.uuid4(), datos)

    assert error.value.status_code == 409
    assert db.rollback.call_count == servicio._MAX_CONCURRENCY_RETRIES

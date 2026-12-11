import uuid
from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import Center, Emergency, EmergencyStatus, EmergencyType, UserRole
from app.schemas.center import CreateEmergencyDTO
from app.services.admin_service import (
    close_emergency,
    create_emergency,
    list_emergencies,
    parse_emergency_status,
)

pytestmark = pytest.mark.unit


def test_parse_emergency_status_acepta_nulo_y_valores_validos():
    assert parse_emergency_status(None) is None
    assert parse_emergency_status("activa") == EmergencyStatus.ACTIVA
    assert parse_emergency_status("cerrada") == EmergencyStatus.CERRADA


def test_parse_emergency_status_rechaza_valor_invalido():
    with pytest.raises(HTTPException) as exc:
        parse_emergency_status("pendiente")

    assert exc.value.status_code == 422


def test_create_emergency_nace_activa_sin_centros(db):
    dto = create_emergency(
        db,
        CreateEmergencyDTO(
            nombre="Incendio forestal Valparaíso 2026",
            tipo=EmergencyType.INCENDIO,
            zona="Valparaíso",
            fechaInicio=date(2026, 7, 5),
        ),
    )

    assert dto.estado == "activa"
    assert dto.total_centros == 0
    assert dto.cobertura == 0

    guardada = db.get(Emergency, uuid.UUID(dto.id))
    assert guardada is not None
    assert guardada.estado == EmergencyStatus.ACTIVA


def test_list_emergencies_filtra_por_estado_y_ordena_desc(db, crear_emergencia):
    crear_emergencia(
        nombre="Aluvión Norte",
        tipo=EmergencyType.ALUVION,
        fecha_inicio=date(2026, 5, 1),
        estado=EmergencyStatus.CERRADA,
    )
    crear_emergencia(
        nombre="Terremoto Sur",
        tipo=EmergencyType.TERREMOTO,
        fecha_inicio=date(2026, 8, 10),
        estado=EmergencyStatus.ACTIVA,
    )

    todas = list_emergencies(db)
    assert [e.nombre for e in todas] == ["Terremoto Sur", "Aluvión Norte"]

    solo_activas = list_emergencies(db, estado="activa")
    assert [e.nombre for e in solo_activas] == ["Terremoto Sur"]

    solo_cerradas = list_emergencies(db, estado="cerrada")
    assert [e.nombre for e in solo_cerradas] == ["Aluvión Norte"]


def test_list_emergencies_rechaza_estado_invalido(db):
    with pytest.raises(HTTPException) as exc:
        list_emergencies(db, estado="desconocido")

    assert exc.value.status_code == 422


def test_close_emergency_cierra_y_conserva_vinculo_de_centros(
    db, crear_usuario, crear_organizacion, crear_emergencia, crear_centro
):
    u = crear_usuario("org-em@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u)
    emergencia = crear_emergencia(estado=EmergencyStatus.ACTIVA)
    centro = crear_centro(org, emergency_id=emergencia.id)

    cerrada = close_emergency(db, emergencia.id)
    assert cerrada.estado == "cerrada"
    assert cerrada.total_centros == 1

    db.expire_all()
    centro_db = db.scalar(select(Center).where(Center.id == centro.id))
    assert centro_db.emergency_id == emergencia.id


def test_close_emergency_404_si_no_existe_y_409_si_ya_cerrada(db, crear_emergencia):
    with pytest.raises(HTTPException) as exc_404:
        close_emergency(db, uuid.uuid4())
    assert exc_404.value.status_code == 404

    cerrada = crear_emergencia(estado=EmergencyStatus.CERRADA)
    with pytest.raises(HTTPException) as exc_409:
        close_emergency(db, cerrada.id)
    assert exc_409.value.status_code == 409

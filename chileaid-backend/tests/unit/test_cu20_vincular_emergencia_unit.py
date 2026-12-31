import uuid

import pytest
from fastapi import HTTPException

from app.models import Center, EmergencyStatus, OrganizationStatus, UserRole
from app.schemas.org import CenterCreateDTO, CenterUpdateDTO
from app.services.org_service import (
    _resolve_linkable_emergency,
    create_center_for_organization,
    update_center_for_organization,
)

pytestmark = pytest.mark.unit


def test_resolve_linkable_emergency_valida_404_y_422(db, crear_emergencia):
    activa = crear_emergencia(estado=EmergencyStatus.ACTIVA)
    cerrada = crear_emergencia(estado=EmergencyStatus.CERRADA)

    assert _resolve_linkable_emergency(db, activa.id).id == activa.id

    with pytest.raises(HTTPException) as exc_404:
        _resolve_linkable_emergency(db, uuid.uuid4())
    assert exc_404.value.status_code == 404

    with pytest.raises(HTTPException) as exc_422:
        _resolve_linkable_emergency(db, cerrada.id)
    assert exc_422.value.status_code == 422


def test_create_center_vincula_emergencia_y_rechaza_duplicado(
    db, crear_usuario, crear_organizacion, crear_emergencia
):
    u = crear_usuario("org-u20a@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u, estado=OrganizationStatus.ACTIVA)
    emergencia = crear_emergencia(estado=EmergencyStatus.ACTIVA)

    payload = CenterCreateDTO(
        nombre="Centro U20",
        direccion="Av. Prat 100",
        zona="Concepción",
        latitud=-36.82,
        longitud=-73.04,
        emergencyId=emergencia.id,
    )
    dto = create_center_for_organization(db, org.id, payload)
    assert dto.emergencia.id == str(emergencia.id)

    with pytest.raises(HTTPException) as exc_409:
        create_center_for_organization(db, org.id, payload)
    assert exc_409.value.status_code == 409


def test_update_center_vincula_desvincula_y_conserva_historico(
    db, crear_usuario, crear_organizacion, crear_centro, crear_emergencia
):
    u = crear_usuario("org-u20b@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u, estado=OrganizationStatus.ACTIVA)
    emergencia_activa = crear_emergencia(nombre="Activa", estado=EmergencyStatus.ACTIVA)
    emergencia_cerrada = crear_emergencia(nombre="Cerrada", estado=EmergencyStatus.CERRADA)

    # Sin centro -> 404
    with pytest.raises(HTTPException) as exc_404:
        update_center_for_organization(
            db,
            org.id,
            CenterUpdateDTO(
                nombre="X",
                direccion="Y",
                zona="Z",
                latitud=-36.8,
                longitud=-73.0,
                emergencyId=None,
            ),
        )
    assert exc_404.value.status_code == 404

    centro = crear_centro(org, latitud=-36.82, longitud=-73.04)

    # Vincular a activa
    dto1 = update_center_for_organization(
        db,
        org.id,
        CenterUpdateDTO(
            nombre="Centro Editado",
            direccion="Av. Prat 200",
            zona="Concepción",
            latitud=-36.82,
            longitud=-73.04,
            emergencyId=emergencia_activa.id,
        ),
    )
    assert dto1.emergencia.id == str(emergencia_activa.id)

    # Desvincular (emergencyId=None)
    dto2 = update_center_for_organization(
        db,
        org.id,
        CenterUpdateDTO(
            nombre="Centro Editado",
            direccion="Av. Prat 200",
            zona="Concepción",
            latitud=-36.82,
            longitud=-73.04,
            emergencyId=None,
        ),
    )
    assert dto2.emergencia is None

    # Preserva vínculo histórico a emergencia cerrada si no cambia el emergencyId
    centro_db = db.get(Center, centro.id)
    centro_db.emergency_id = emergencia_cerrada.id
    db.commit()

    dto3 = update_center_for_organization(
        db,
        org.id,
        CenterUpdateDTO(
            nombre="Centro Histórico",
            direccion="Av. Prat 200",
            zona="Concepción",
            latitud=-36.82,
            longitud=-73.04,
            emergencyId=emergencia_cerrada.id,
        ),
    )
    assert dto3.nombre == "Centro Histórico"
    assert dto3.emergencia.id == str(emergencia_cerrada.id)

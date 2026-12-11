from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.security import verify_password
from app.models import (
    ActivityLog,
    ActivityType,
    Organization,
    OrganizationStatus,
    User,
    UserRole,
)
from app.schemas.auth import OrgRegisterRequest
from app.services.org_service import register_organization
from tests.cu01_helpers import datos_registro

pytestmark = pytest.mark.unit


def test_registro_pendiente_sin_emitir_sesion(db):
    resultado = register_organization(db, OrgRegisterRequest(**datos_registro()))

    assert resultado is None
    usuario = db.scalar(select(User))
    organizacion = db.scalar(select(Organization))
    assert usuario.role == UserRole.ORG
    assert usuario.email == "nueva.org@chileaid.cl"
    assert usuario.password_hash != "secreta123"
    assert verify_password("secreta123", usuario.password_hash)
    assert organizacion.user_id == usuario.id
    assert organizacion.estado == OrganizationStatus.PENDIENTE
    assert organizacion.nombre == "Fundación Manos Unidas"
    evento = db.scalar(select(ActivityLog))
    assert evento.tipo == ActivityType.ORG_REGISTRADA
    assert evento.organization_id == organizacion.id


@pytest.mark.parametrize("rol", list(UserRole))
def test_email_duplicado_no_crea_cuenta_organizacion_ni_evento(db, crear_usuario, rol):
    original = crear_usuario("nueva.org@chileaid.cl", role=rol)

    with pytest.raises(HTTPException) as error:
        register_organization(db, OrgRegisterRequest(**datos_registro()))

    assert error.value.status_code == 409
    assert "email" in error.value.detail.lower()
    assert db.scalars(select(User)).all() == [original]
    assert db.scalar(select(func.count()).select_from(Organization)) == 0
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 0


def test_registro_sin_rut_en_region_extrema(db):
    datos = datos_registro(region="Magallanes y de la Antártica Chilena")
    datos.pop("rut")

    register_organization(db, OrgRegisterRequest(**datos))

    organizacion = db.scalar(select(Organization))
    assert organizacion.rut is None
    assert organizacion.estado == OrganizationStatus.PENDIENTE
    assert organizacion.region == datos["region"]


@pytest.mark.parametrize("cambios", [
    {"region": "Magallanes"},
    {"region": "Seleccione una región"},
    {"email": "sin-arroba"},
    {"confirmPassword": "otra-clave"},
    {"password": "", "confirmPassword": ""},
    {"tipoCentro": "desconocido"},
    *({campo: "   "} for campo in
      ("nombre", "direccion", "contactoNombre", "telefono", "region")),
])
def test_rechaza_datos_invalidos(cambios):
    with pytest.raises(ValidationError):
        OrgRegisterRequest(**datos_registro(**cambios))


def test_rut_duplicado_revierte_toda_la_transaccion(db):
    register_organization(db, OrgRegisterRequest(**datos_registro()))

    with pytest.raises(IntegrityError):
        register_organization(
            db, OrgRegisterRequest(**datos_registro(email="otra@prueba.cl"))
        )

    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert db.scalar(select(func.count()).select_from(Organization)) == 1
    assert db.scalar(select(func.count()).select_from(ActivityLog)) == 1


def test_error_al_confirmar_revierte_la_transaccion():
    db = Mock()
    db.scalar.return_value = None
    db.commit.side_effect = RuntimeError("Fallo al confirmar")

    with pytest.raises(RuntimeError, match="Fallo al confirmar"):
        register_organization(db, OrgRegisterRequest(**datos_registro()))

    db.rollback.assert_called_once_with()

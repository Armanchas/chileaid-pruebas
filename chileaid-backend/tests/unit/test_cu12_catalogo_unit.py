import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app.models import Insumo, InsumoCategory, NeedStatus, UserRole
from app.schemas.admin import CreateInsumoDTO
from app.services.admin_service import create_insumo, delete_insumo

pytestmark = pytest.mark.unit


def dto(nombre="Pañales", categoria=InsumoCategory.HIGIENE, unidad="paquetes"):
    return CreateInsumoDTO(nombre=nombre, categoria=categoria, unidad=unidad)


def total_insumos(db):
    return db.scalar(select(func.count()).select_from(Insumo))


@pytest.fixture
def centro(crear_usuario, crear_organizacion, crear_centro):
    usuario = crear_usuario("org@prueba.cl", role=UserRole.ORG)
    return crear_centro(crear_organizacion(usuario))


def test_create_insumo_nuevo_queda_activo(db):
    creado = create_insumo(db, dto(nombre="  Pañales  "))

    assert creado.nombre == "Pañales"
    assert creado.categoria == "higiene"
    assert creado.unidad == "paquetes"
    assert creado.activo is True
    assert db.get(Insumo, uuid.UUID(creado.id)) is not None


def test_create_insumo_con_nombre_activo_repetido_da_409(db, crear_insumo):
    crear_insumo(nombre="Agua embotellada")

    with pytest.raises(HTTPException) as exc:
        create_insumo(db, dto(nombre="AGUA EMBOTELLADA"))

    assert exc.value.status_code == 409
    assert total_insumos(db) == 1


def test_create_insumo_reactiva_el_dado_de_baja_con_los_datos_nuevos(db, crear_insumo):
    antiguo = crear_insumo(
        nombre="agua embotellada", categoria=InsumoCategory.OTROS, unidad="cajas", activo=False
    )

    reactivado = create_insumo(
        db, dto(nombre="Agua embotellada", categoria=InsumoCategory.AGUA, unidad="litros")
    )

    assert reactivado.id == str(antiguo.id)
    assert reactivado.nombre == "Agua embotellada"
    assert reactivado.categoria == "agua"
    assert reactivado.unidad == "litros"
    assert reactivado.activo is True
    assert total_insumos(db) == 1


def test_delete_insumo_sin_uso_hace_baja_logica(db, crear_insumo):
    insumo = crear_insumo()

    resultado = delete_insumo(db, insumo.id)

    assert resultado.success is True
    db.refresh(insumo)
    assert insumo.activo is False


def test_delete_insumo_inexistente_da_404(db):
    with pytest.raises(HTTPException) as exc:
        delete_insumo(db, uuid.uuid4())

    assert exc.value.status_code == 404


def test_delete_insumo_ya_inactivo_da_404(db, crear_insumo):
    insumo = crear_insumo(activo=False)

    with pytest.raises(HTTPException) as exc:
        delete_insumo(db, insumo.id)

    assert exc.value.status_code == 404


def test_delete_insumo_usado_por_necesidad_activa_da_409(
    db, crear_insumo, crear_necesidad, centro
):
    insumo = crear_insumo()
    crear_necesidad(centro, insumo, estado=NeedStatus.ACTIVA)

    with pytest.raises(HTTPException) as exc:
        delete_insumo(db, insumo.id)

    assert exc.value.status_code == 409
    db.refresh(insumo)
    assert insumo.activo is True


@pytest.mark.parametrize("estado", [s for s in NeedStatus if s != NeedStatus.ACTIVA])
def test_delete_insumo_con_necesidades_no_activas_se_permite(
    db, crear_insumo, crear_necesidad, centro, estado
):
    insumo = crear_insumo()
    crear_necesidad(centro, insumo, estado=estado)

    assert delete_insumo(db, insumo.id).success is True

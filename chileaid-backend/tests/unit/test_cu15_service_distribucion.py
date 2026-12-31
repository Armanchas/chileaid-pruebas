import uuid
from datetime import date, timedelta

import pytest
from fastapi import HTTPException

from app.models import (
    CenterStatus,
    DistributionLot,
    InsumoCategory,
    LotSalida,
    NeedStatus,
    TipoCentro,
    UserRole,
)
from app.schemas.distribution import CreateLotDTO
from app.services import distribution_service

pytestmark = pytest.mark.unit


def _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, sufijo, tipo_centro=TipoCentro.AMBOS, estado=CenterStatus.ACTIVO):
    usuario = crear_usuario(f"org-dist-{sufijo}@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre=f"Org {sufijo}", tipo_centro=tipo_centro)
    centro = crear_centro(org, nombre=f"Centro {sufijo}", estado=estado)
    return org, centro


def _solicitud(insumo_id, cantidad, tipo=LotSalida.ENVIADO_A_TERRENO, destino="Sector norte"):
    return CreateLotDTO(
        insumoId=str(insumo_id),
        cantidad=cantidad,
        tipo=tipo,
        destino=destino,
    )


def test_get_stock_sin_centro_devuelve_lista_vacia(db, crear_usuario, crear_organizacion):
    usuario = crear_usuario("org-sin-centro-dist@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Org sin centro")

    assert distribution_service.get_stock(db, org.id) == []


def test_get_stock_sin_ingresos_devuelve_lista_vacia(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    org, centro = _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, "vacio")
    insumo = crear_insumo(nombre="Agua vacía")
    crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_recibida=0)

    assert distribution_service.get_stock(db, org.id) == []


def test_get_stock_calcula_recibido_menos_distribuido_y_ordena(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    org, centro = _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, "stock")
    agua = crear_insumo(nombre="Agua stock", categoria=InsumoCategory.AGUA, unidad="litros")
    arroz = crear_insumo(nombre="Arroz stock", categoria=InsumoCategory.ALIMENTOS, unidad="kilos")
    crear_necesidad(centro, agua, cantidad_requerida=100, cantidad_recibida=80)
    crear_necesidad(centro, arroz, cantidad_requerida=100, cantidad_recibida=50)
    db.add(DistributionLot(
        center_id=centro.id, insumo_id=agua.id, cantidad=80,
        tipo=LotSalida.ENVIADO_A_TERRENO, destino="Sector 1", fecha=date.today(),
    ))
    db.add(DistributionLot(
        center_id=centro.id, insumo_id=arroz.id, cantidad=10,
        tipo=LotSalida.ENTREGADO_A_BENEFICIARIO, destino="Sector 2", fecha=date.today(),
    ))
    db.commit()

    stock = distribution_service.get_stock(db, org.id)

    assert [s.insumo_nombre for s in stock] == ["Agua stock", "Arroz stock"]
    assert stock[0].cantidad_disponible == 0
    assert stock[0].categoria == "agua"
    assert stock[0].unidad == "litros"
    assert stock[1].cantidad_disponible == 40


def test_get_lots_sin_centro_devuelve_lista_vacia(db, crear_usuario, crear_organizacion):
    usuario = crear_usuario("org-lotes-vacios@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Org lotes vacíos")

    assert distribution_service.get_lots(db, org.id) == []


def test_get_lots_devuelve_historial_mas_recientes_primero(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo
):
    org, centro = _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, "lotes")
    insumo = crear_insumo(nombre="Frazadas lotes", categoria=InsumoCategory.OTROS, unidad="unidades")
    hoy = date.today()
    db.add_all([
        DistributionLot(
            center_id=centro.id, insumo_id=insumo.id, cantidad=5,
            tipo=LotSalida.ENVIADO_A_TERRENO, destino="Antiguo", fecha=hoy - timedelta(days=2),
        ),
        DistributionLot(
            center_id=centro.id, insumo_id=insumo.id, cantidad=9,
            tipo=LotSalida.ENTREGADO_A_BENEFICIARIO, destino="Reciente", fecha=hoy,
        ),
    ])
    db.commit()

    lotes = distribution_service.get_lots(db, org.id)

    assert [l.destino for l in lotes] == ["Reciente", "Antiguo"]
    assert lotes[0].cantidad == 9
    assert lotes[0].insumo_nombre == "Frazadas lotes"
    assert lotes[0].categoria == insumo.categoria.value
    assert lotes[0].unidad == "unidades"
    assert lotes[0].tipo == LotSalida.ENTREGADO_A_BENEFICIARIO.value
    assert lotes[0].fecha == hoy.isoformat()


def test_create_lot_sin_centro_404(db, crear_usuario, crear_organizacion, crear_insumo):
    usuario = crear_usuario("org-crear-sin-centro@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Org crear sin centro")
    insumo = crear_insumo(nombre="Agua sin centro")

    with pytest.raises(HTTPException) as error:
        distribution_service.create_lot(db, org.id, _solicitud(insumo.id, 1))

    assert error.value.status_code == 404


def test_create_lot_centro_cerrado_409(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo
):
    org, _centro = _crear_org_centro(
        db, crear_usuario, crear_organizacion, crear_centro, "cerrado", estado=CenterStatus.CERRADO
    )
    insumo = crear_insumo(nombre="Agua cerrada")

    with pytest.raises(HTTPException) as error:
        distribution_service.create_lot(db, org.id, _solicitud(insumo.id, 1))

    assert error.value.status_code == 409


def test_create_lot_tipo_no_permitido_422(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    org, centro = _crear_org_centro(
        db, crear_usuario, crear_organizacion, crear_centro, "tipo", tipo_centro=TipoCentro.CENTRO_ACOPIO
    )
    insumo = crear_insumo(nombre="Agua tipo")
    crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_recibida=10)

    with pytest.raises(HTTPException) as error:
        distribution_service.create_lot(
            db, org.id, _solicitud(insumo.id, 1, tipo=LotSalida.ENTREGADO_A_BENEFICIARIO)
        )

    assert error.value.status_code == 422


def test_create_lot_insumo_inexistente_404(
    db, crear_usuario, crear_organizacion, crear_centro
):
    org, _centro = _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, "insumo")

    with pytest.raises(HTTPException) as error:
        distribution_service.create_lot(db, org.id, _solicitud(uuid.uuid4(), 1))

    assert error.value.status_code == 404


def test_create_lot_stock_insuficiente_422(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    org, centro = _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, "insuficiente")
    insumo = crear_insumo(nombre="Agua insuficiente")
    crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_recibida=5)
    db.add(DistributionLot(
        center_id=centro.id, insumo_id=insumo.id, cantidad=2,
        tipo=LotSalida.ENVIADO_A_TERRENO, destino="Sector 1", fecha=date.today(),
    ))
    db.commit()

    with pytest.raises(HTTPException) as error:
        distribution_service.create_lot(db, org.id, _solicitud(insumo.id, 4))

    assert error.value.status_code == 422
    assert "disponible 3" in error.value.detail


def test_create_lot_exitoso_rebaja_stock_y_registra_historial(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    org, centro = _crear_org_centro(db, crear_usuario, crear_organizacion, crear_centro, "exito")
    insumo = crear_insumo(nombre="Agua exitosa", categoria=InsumoCategory.AGUA, unidad="litros")
    crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_recibida=8)

    lote = distribution_service.create_lot(
        db, org.id, _solicitud(insumo.id, 5, tipo=LotSalida.ENTREGADO_A_BENEFICIARIO, destino="Albergue")
    )

    assert lote.cantidad == 5
    assert lote.insumo_id == str(insumo.id)
    assert lote.insumo_nombre == "Agua exitosa"
    assert lote.tipo == LotSalida.ENTREGADO_A_BENEFICIARIO.value
    assert lote.destino == "Albergue"
    assert lote.fecha == date.today().isoformat()
    assert distribution_service.get_stock(db, org.id)[0].cantidad_disponible == 3
    assert len(distribution_service.get_lots(db, org.id)) == 1

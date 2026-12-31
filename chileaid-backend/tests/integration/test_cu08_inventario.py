import pytest

from app.models import (
    Center,
    CenterStatus,
    DistributionLot,
    Insumo,
    InsumoCategory,
    LotSalida,
    Need,
    NeedStatus,
    UserRole,
)

pytestmark = pytest.mark.integracion

def _crear_insumo(db, nombre="Agua embotellada"):
    insumo = Insumo(nombre=nombre, categoria=InsumoCategory.AGUA, unidad="litros")
    db.add(insumo)
    db.commit()
    return insumo

def _crear_centro(db, organization_id, nombre="Centro de prueba", estado=CenterStatus.ACTIVO):
    centro = Center(
        nombre=nombre,
        organization_id=organization_id,
        zona="Norte",
        direccion="Calle 123",
        estado=estado,
    )
    db.add(centro)
    db.commit()
    return centro

def _crear_need(db, center_id, insumo_id, requerida=500, comprometida=0, recibida=0):
    need = Need(
        center_id=center_id,
        insumo_id=insumo_id,
        cantidad_requerida=requerida,
        cantidad_comprometida=comprometida,
        cantidad_recibida=recibida,
        estado=NeedStatus.ACTIVA,
    )
    db.add(need)
    db.commit()
    return need

def _crear_lote(db, center_id, insumo_id, cantidad, tipo=LotSalida.ENVIADO_A_TERRENO, destino="Sector norte"):
    lote = DistributionLot(
        center_id=center_id,
        insumo_id=insumo_id,
        cantidad=cantidad,
        tipo=tipo,
        destino=destino,
        fecha=__import__("datetime").date.today(),
    )
    db.add(lote)
    db.commit()
    return lote

def _crear_org_con_centro(db, crear_usuario, crear_organizacion, sufijo, estado_centro=CenterStatus.ACTIVO):
    usuario_org = crear_usuario(
        f"org-{sufijo}@test.cl", password="clave-1234", role=UserRole.ORG
    )
    organizacion = crear_organizacion(usuario_org, nombre=f"Org {sufijo}")
    centro = _crear_centro(db, organizacion.id, nombre=f"Centro {sufijo}", estado=estado_centro)
    return usuario_org, organizacion, centro


def test_tc_cu08_01_stock_igual_a_lo_recibido_menos_lo_distribuido(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """TC-CU08-01: Stock igual a lo recibido menos lo distribuido."""
    usuario_org, _org, centro = _crear_org_con_centro(db, crear_usuario, crear_organizacion, "tc0801")
    insumo = _crear_insumo(db, nombre="Agua embotellada")
    _crear_need(db, centro.id, insumo.id, requerida=500, recibida=300)
    _crear_lote(db, centro.id, insumo.id, cantidad=100)

    headers = autenticar(usuario_org.email, "clave-1234")

    resp_stock = client.get("/org/stock", headers=headers)
    assert resp_stock.status_code == 200
    stock = resp_stock.json()
    assert len(stock) == 1
    assert stock[0]["insumoNombre"] == "Agua embotellada"
    assert stock[0]["cantidadDisponible"] == 200  # 300 recibidos - 100 distribuidos

    resp_lotes = client.get("/org/lots", headers=headers)
    assert resp_lotes.status_code == 200
    lotes = resp_lotes.json()
    assert len(lotes) == 1
    assert lotes[0]["cantidad"] == 100
    assert lotes[0]["insumoNombre"] == "Agua embotellada"

def test_tc_cu08_02_rol_sin_permiso_recibe_403(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """TC-CU08-02: Un rol sin permiso recibe 403."""
    _usuario_org, _org, centro = _crear_org_con_centro(db, crear_usuario, crear_organizacion, "tc0802")
    insumo = _crear_insumo(db, nombre="Agua TC0802")
    _crear_need(db, centro.id, insumo.id, requerida=100, recibida=50)

    donante = crear_usuario("pedro.soto@gmail.com", password="clave-1234", role=UserRole.DONOR)
    headers_donante = autenticar(donante.email, "clave-1234")

    respuesta = client.get("/org/stock", headers=headers_donante)
    assert respuesta.status_code == 403

def test_tc_cu08_03_stock_cero_sigue_en_lista_y_despachar_mas_da_422(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """TC-CU08-03: El insumo con stock 0 sigue en la lista; despachar más: 422."""
    usuario_org, _org, centro = _crear_org_con_centro(db, crear_usuario, crear_organizacion, "tc0803")
    insumo = _crear_insumo(db, nombre="Agua TC0803")
    _crear_need(db, centro.id, insumo.id, requerida=500, recibida=300)

    headers = autenticar(usuario_org.email, "clave-1234")

    # Paso 1: registrar lote por el total restante (deja stock en 0)
    resp_lote = client.post(
        "/org/lots",
        json={
            "insumoId": str(insumo.id),
            "cantidad": 300,
            "tipo": "enviado_a_terreno",
            "destino": "Sector norte",
        },
        headers=headers,
    )
    assert resp_lote.status_code == 201

    # Paso 2: consultar inventario, el insumo sigue listado con disponible 0
    resp_stock = client.get("/org/stock", headers=headers)
    assert resp_stock.status_code == 200
    stock = resp_stock.json()
    item = next((s for s in stock if s["insumoNombre"] == "Agua TC0803"), None)
    assert item is not None
    assert item["cantidadDisponible"] == 0

    # Paso 3: intentar despachar 1 unidad más -> 422
    resp_extra = client.post(
        "/org/lots",
        json={
            "insumoId": str(insumo.id),
            "cantidad": 1,
            "tipo": "enviado_a_terreno",
            "destino": "Sector norte",
        },
        headers=headers,
    )
    assert resp_extra.status_code == 422

def test_tc_cu08_extra_no_permitir_despacho_desde_centro_cerrado(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """Caso faltante (rojo): no se debe permitir registrar una salida si el centro está cerrado."""
    usuario_org, _org, centro = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc0804", estado_centro=CenterStatus.CERRADO
    )
    insumo = _crear_insumo(db, nombre="Agua TC0804")
    _crear_need(db, centro.id, insumo.id, requerida=100, recibida=50)

    headers = autenticar(usuario_org.email, "clave-1234")
    respuesta = client.post(
        "/org/lots",
        json={
            "insumoId": str(insumo.id),
            "cantidad": 10,
            "tipo": "enviado_a_terreno",
            "destino": "Sector norte",
        },
        headers=headers,
    )

    # No debe permitir despachar desde un centro cerrado.
    assert respuesta.status_code == 409

    db.expire_all()
    lotes = db.query(DistributionLot).filter(DistributionLot.center_id == centro.id).all()
    assert len(lotes) == 0

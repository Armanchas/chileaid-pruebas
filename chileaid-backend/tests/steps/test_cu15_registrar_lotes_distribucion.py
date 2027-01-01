import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import DistributionLot, InsumoCategory, TipoCentro, UserRole

scenarios("../features/cu15_registrar_lotes_distribucion.feature")


@pytest.fixture
def ctx():
    return {}


@given(parsers.parse('una organización con centro "{tipo_centro}" y {recibida:d} unidades recibidas de "{nombre}"'))
def organizacion_con_stock(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad, autenticar, ctx, tipo_centro, recibida, nombre
):
    usuario = crear_usuario("org-cu15@test.cl", password="clave-1234", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Org CU15", tipo_centro=TipoCentro(tipo_centro))
    centro = crear_centro(org, nombre="Centro CU15")
    insumo = crear_insumo(nombre=nombre, categoria=InsumoCategory.AGUA, unidad="unidades")
    crear_necesidad(centro, insumo, cantidad_requerida=recibida, cantidad_recibida=recibida)
    ctx.update(
        headers=autenticar(usuario.email, "clave-1234"),
        insumo=insumo,
        centro_id=centro.id,
    )


@when(parsers.parse('registra una salida de {cantidad:d} unidades de "{nombre}" tipo "{tipo}" con destino "{destino}"'), target_fixture="respuesta")
@when(parsers.parse('registra una salida de {cantidad:d} unidad de "{nombre}" tipo "{tipo}" con destino "{destino}"'), target_fixture="respuesta")
def registrar_salida(client, ctx, cantidad, nombre, tipo, destino):
    return client.post(
        "/org/lots",
        json={
            "insumoId": str(ctx["insumo"].id),
            "cantidad": cantidad,
            "tipo": tipo,
            "destino": destino,
        },
        headers=ctx["headers"],
    )


@then(parsers.parse('el sistema registra el lote con {cantidad:d} unidades y destino "{destino}"'))
def lote_registrado(db, respuesta, ctx, cantidad, destino):
    assert respuesta.status_code == 201, respuesta.text
    body = respuesta.json()
    assert body["cantidad"] == cantidad
    assert body["destino"] == destino
    assert body["insumoId"] == str(ctx["insumo"].id)
    db.expire_all()
    lots = db.query(DistributionLot).filter_by(center_id=ctx["centro_id"]).all()
    assert len(lots) == 1
    assert lots[0].cantidad == cantidad


@then(parsers.parse('el stock disponible de "{nombre}" queda en {disponible:d}'))
@then(parsers.parse('el stock disponible de "{nombre}" sigue en {disponible:d}'))
@then(parsers.parse('el inventario sigue mostrando "{nombre}" con stock disponible {disponible:d}'))
def stock_disponible(client, ctx, nombre, disponible):
    resp = client.get("/org/stock", headers=ctx["headers"])
    assert resp.status_code == 200
    item = next(s for s in resp.json() if s["insumoNombre"] == nombre)
    assert item["cantidadDisponible"] == disponible


@then(parsers.parse('el sistema rechaza el despacho con estado {status:d} y el mensaje "{mensaje}"'))
def despacho_rechazado(respuesta, status, mensaje):
    assert respuesta.status_code == status
    assert respuesta.json()["detail"] == mensaje


@then("no se registra ningún lote")
def sin_lotes(client, ctx):
    resp = client.get("/org/lots", headers=ctx["headers"])
    assert resp.status_code == 200
    assert resp.json() == []

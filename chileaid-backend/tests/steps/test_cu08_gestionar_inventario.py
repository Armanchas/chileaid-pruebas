import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import (
    Center, CenterStatus, DistributionLot, Insumo, InsumoCategory,
    LotSalida, Need, NeedStatus, UserRole,
)

scenarios("../features/test_cu08_gestionar_inventario.feature")


@pytest.fixture
def ctx():
    return {"insumos": {}}


def _crear_centro_con_insumo(db, crear_usuario, crear_organizacion, autenticar, sufijo, nombre_insumo, recibida, distribuida=0):
    usuario = crear_usuario(f"org-{sufijo}@test.cl", password="clave-1234", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre=f"Org {sufijo}")
    centro = Center(nombre=f"Centro {sufijo}", organization_id=org.id, zona="Norte", direccion="Calle 123", estado=CenterStatus.ACTIVO)
    insumo = Insumo(nombre=nombre_insumo, categoria=InsumoCategory.AGUA, unidad="litros")
    db.add_all([centro, insumo]); db.commit()

    db.add(Need(center_id=centro.id, insumo_id=insumo.id, cantidad_requerida=500,
                cantidad_comprometida=0, cantidad_recibida=recibida, estado=NeedStatus.ACTIVA))
    db.commit()
    if distribuida > 0:
        db.add(DistributionLot(center_id=centro.id, insumo_id=insumo.id, cantidad=distribuida,
                               tipo=LotSalida.ENVIADO_A_TERRENO, destino="Sector norte",
                               fecha=__import__("datetime").date.today()))
        db.commit()
    return usuario, insumo


@given(parsers.parse('un centro con {recibida:d} unidades recibidas y {distribuida:d} distribuidas de "{nombre}"'))
def centro_con_stock(db, crear_usuario, crear_organizacion, autenticar, ctx, recibida, distribuida, nombre):
    usuario, insumo = _crear_centro_con_insumo(db, crear_usuario, crear_organizacion, autenticar, "tc0801", nombre, recibida, distribuida)
    ctx["headers"] = autenticar(usuario.email, "clave-1234")
    ctx["insumos"][nombre] = insumo


@given(parsers.parse('un centro con {recibida:d} unidades recibidas de "{nombre}"'))
def centro_con_recibidas(db, crear_usuario, crear_organizacion, autenticar, ctx, recibida, nombre):
    usuario, insumo = _crear_centro_con_insumo(db, crear_usuario, crear_organizacion, autenticar, "tc0803", nombre, recibida, 0)
    ctx["headers"] = autenticar(usuario.email, "clave-1234")
    ctx["insumos"][nombre] = insumo


@given("un donante autenticado")
def donante_autenticado(crear_usuario, autenticar, ctx):
    donante = crear_usuario("pedro.soto@gmail.com", password="clave-1234", role=UserRole.DONOR)
    ctx["headers"] = autenticar(donante.email, "clave-1234")


@when("la organización consulta el inventario", target_fixture="respuesta_stock")
def consultar_inventario(client, ctx):
    return client.get("/org/stock", headers=ctx["headers"])


@when("el donante intenta consultar el stock de la organización", target_fixture="respuesta")
def donante_consulta_stock(client, ctx):
    return client.get("/org/stock", headers=ctx["headers"])


@when(parsers.parse('la organización registra una salida de {cantidad:d} unidades de "{nombre}"'), target_fixture="respuesta")
@when(parsers.parse('la organización registra una salida de {cantidad:d} unidad de "{nombre}"'), target_fixture="respuesta")
def registrar_salida(client, ctx, cantidad, nombre):
    insumo = ctx["insumos"][nombre]
    return client.post("/org/lots", json={
        "insumoId": str(insumo.id), "cantidad": cantidad,
        "tipo": "enviado_a_terreno", "destino": "Sector norte",
    }, headers=ctx["headers"])


@then(parsers.parse('el stock disponible de "{nombre}" es {disponible:d}'))
def stock_disponible(respuesta_stock, nombre, disponible):
    assert respuesta_stock.status_code == 200
    item = next(s for s in respuesta_stock.json() if s["insumoNombre"] == nombre)
    assert item["cantidadDisponible"] == disponible


@then(parsers.parse("el historial muestra {n:d} lote distribuido"))
def historial_lotes(client, ctx, n):
    resp = client.get("/org/lots", headers=ctx["headers"])
    assert resp.status_code == 200
    assert len(resp.json()) == n


@then(parsers.parse("el sistema deniega el acceso con estado {status:d}"))
def acceso_denegado(respuesta, status):
    assert respuesta.status_code == status


@then(parsers.parse('el insumo "{nombre}" aparece con stock disponible {disponible:d}'))
def insumo_con_stock_cero(respuesta_stock, nombre, disponible):
    assert respuesta_stock.status_code == 200
    item = next((s for s in respuesta_stock.json() if s["insumoNombre"] == nombre), None)
    assert item is not None
    assert item["cantidadDisponible"] == disponible


@then(parsers.parse("el sistema rechaza el despacho con estado {status:d}"))
def despacho_rechazado(respuesta, status):
    assert respuesta.status_code == status

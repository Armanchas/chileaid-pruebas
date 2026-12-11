import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.models import (
    Center, CenterStatus, Donation, DonationItem, DonationStatus,
    Insumo, InsumoCategory, Need, NeedStatus, UserRole,
)

scenarios("../features/cu07_confirmar_recepcion.feature")

@pytest.fixture
def ctx():
    return {}


def crear_escenario(db, crear_usuario, crear_organizacion, sufijo, codigo, cantidad, comprometida=True):
    usuario = crear_usuario(f"org-{sufijo}@test.cl", password="clave-1234", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre=f"Org {sufijo}")
    centro = Center(nombre=f"Centro {sufijo}", organization_id=org.id, zona="Norte", direccion="Calle 123", estado=CenterStatus.ACTIVO)
    insumo = Insumo(nombre=f"Insumo {sufijo}", categoria=InsumoCategory.AGUA, unidad="litros")
    db.add_all([centro, insumo]); db.commit()

    need = Need(center_id=centro.id, insumo_id=insumo.id, cantidad_requerida=10,
                cantidad_comprometida=cantidad if comprometida else 0, cantidad_recibida=0, estado=NeedStatus.ACTIVA)
    db.add(need); db.commit()

    donante = crear_usuario(f"donante-{sufijo}@test.cl", password="clave-1234", role=UserRole.DONOR)
    donacion = Donation(donor_id=donante.id, codigo_seguimiento=codigo, estado=DonationStatus.PENDIENTE)
    db.add(donacion); db.commit()
    db.add(DonationItem(donation_id=donacion.id, need_id=need.id, cantidad=cantidad, activo=True))
    db.commit()
    return usuario, need, donacion


@given(parsers.parse('una donación pendiente de {cantidad:d} unidades con código "{codigo}" para mi centro'))
def donacion_para_mi_centro(db, crear_usuario, crear_organizacion, autenticar, ctx, cantidad, codigo):
    usuario, need, donacion = crear_escenario(db, crear_usuario, crear_organizacion, codigo.lower(), codigo, cantidad)
    ctx.update(need_id=need.id, donacion_id=donacion.id, cantidad=cantidad,
                headers=autenticar(usuario.email, "clave-1234"))


@given(parsers.parse('una donación pendiente "{codigo}" en el centro de otra organización'))
def donacion_otro_centro(db, crear_usuario, crear_organizacion, autenticar, ctx, codigo):
    # org autenticada (propia) + donación pendiente en el centro de otra org
    usuario_a = crear_usuario("org-propia@test.cl", password="clave-1234", role=UserRole.ORG)
    crear_organizacion(usuario_a, nombre="Org propia")
    ctx["headers"] = autenticar(usuario_a.email, "clave-1234")
    _, need_b, donacion_b = crear_escenario(db, crear_usuario, crear_organizacion, "otro", codigo, 2)
    ctx.update(otra_need_id=need_b.id, otra_donacion_id=donacion_b.id)


@given(parsers.parse('la donación "{codigo}" ya fue confirmada'))
def ya_confirmada(client, ctx, codigo):
    r = client.post("/org/receptions/confirm", json={"codigo": codigo}, headers=ctx["headers"])
    assert r.status_code == 200


@when(parsers.parse('confirmo la recepción con el código "{codigo}"'), target_fixture="respuesta")
def confirmar(client, ctx, codigo):
    return client.post("/org/receptions/confirm", json={"codigo": codigo}, headers=ctx["headers"])


@then(parsers.parse('la donación queda "recibido" y la necesidad suma {cantidad:d} unidades recibidas'))
def confirmada_y_sumada(db, respuesta, ctx, cantidad):
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "recibido"
    db.expire_all()
    assert db.get(Donation, ctx["donacion_id"]).estado == DonationStatus.RECIBIDO
    assert db.get(Need, ctx["need_id"]).cantidad_recibida == cantidad


@then(parsers.parse("el sistema rechaza la confirmación con estado {status:d}"))
def rechazada(respuesta, status):
    assert respuesta.status_code == status


@then("la donación del otro centro no se modifica")
def otro_centro_intacto(db, ctx):
    db.expire_all()
    assert db.get(Donation, ctx["otra_donacion_id"]).estado == DonationStatus.PENDIENTE
    assert db.get(Need, ctx["otra_need_id"]).cantidad_recibida == 0


@then("la necesidad no suma la cantidad recibida dos veces")
def no_suma_dos_veces(db, ctx):
    db.expire_all()
    assert db.get(Need, ctx["need_id"]).cantidad_recibida == ctx["cantidad"]

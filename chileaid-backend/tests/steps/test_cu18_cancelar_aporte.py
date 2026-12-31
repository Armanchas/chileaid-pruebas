import uuid

from pytest_bdd import given, scenarios, then, when

from app.models import (
    Donation,
    DonationItem,
    DonationStatus,
    MotivoCancelacion,
    Need,
    NeedStatus,
    OrganizationStatus,
    UserRole,
)

scenarios("../features/cu18_cancelar_aporte.feature")


@given(
    "un donante con un aporte pendiente que completó una necesidad",
    target_fixture="contexto",
)
def donante_con_aporte_que_completa(
    client,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    u_org = crear_usuario("org-cu18a@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org, estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(org)
    insumo = crear_insumo(nombre="Frazadas CU18", unidad="unidades")
    need = crear_necesidad(centro, insumo, cantidad_requerida=6)

    crear_usuario("donor-cu18a@prueba.cl", role=UserRole.DONOR)
    headers = autenticar("donor-cu18a@prueba.cl")
    resp = client.post(
        "/donations",
        headers=headers,
        json={"items": [{"needId": str(need.id), "cantidad": 6}]},
    )
    assert resp.status_code == 201
    return {
        "headers": headers,
        "donation_id": uuid.UUID(resp.json()["id"]),
        "need_id": need.id,
    }


@given(
    "un donante con sesión iniciada frente a un aporte pendiente de otro donante",
    target_fixture="contexto",
)
def donante_frente_aporte_ajeno(
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    u_org = crear_usuario("org-cu18b@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org, estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(org)
    insumo = crear_insumo(nombre="Arroz CU18", unidad="kg")
    need = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=4)

    dueno = crear_usuario("dueno-cu18b@prueba.cl", role=UserRole.DONOR)
    crear_usuario("ajeno-cu18b@prueba.cl", role=UserRole.DONOR)

    donacion = Donation(
        donor_id=dueno.id,
        codigo_seguimiento="CA-AJENO18B",
        estado=DonationStatus.PENDIENTE,
    )
    donacion.items = [DonationItem(need_id=need.id, cantidad=4)]
    db.add(donacion)
    db.commit()

    return {
        "headers": autenticar("ajeno-cu18b@prueba.cl"),
        "donation_id": donacion.id,
        "need_id": need.id,
    }


@given('un donante con un aporte en estado "recibido"', target_fixture="contexto")
def donante_con_aporte_recibido(
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    u_org = crear_usuario("org-cu18c@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org, estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(org)
    insumo = crear_insumo(nombre="Leche CU18", unidad="litros")
    need = crear_necesidad(
        centro, insumo, cantidad_requerida=10, cantidad_comprometida=5, cantidad_recibida=5
    )

    donante = crear_usuario("donor-cu18c@prueba.cl", role=UserRole.DONOR)
    donacion = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-RECIB18C",
        estado=DonationStatus.RECIBIDO,
    )
    donacion.items = [DonationItem(need_id=need.id, cantidad=5)]
    db.add(donacion)
    db.commit()

    return {
        "headers": autenticar("donor-cu18c@prueba.cl"),
        "donation_id": donacion.id,
        "need_id": need.id,
    }


@when("cancela ese aporte", target_fixture="respuesta")
@when("intenta cancelar el aporte ajeno", target_fixture="respuesta")
@when("intenta cancelar el aporte ya recibido", target_fixture="respuesta")
def ejecutar_cancelacion(client, contexto):
    return client.post(
        f"/donations/{contexto['donation_id']}/cancel",
        headers=contexto["headers"],
    )


@then('el aporte queda en estado "cancelada"')
def verificar_cancelada(db, respuesta, contexto):
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "cancelada"
    assert respuesta.json()["items"][0]["activo"] is False
    assert respuesta.json()["items"][0]["motivoCancelacion"] == "donante"

    db.expire_all()
    don_db = db.get(Donation, contexto["donation_id"])
    assert don_db.estado == DonationStatus.CANCELADA
    assert don_db.items[0].motivo_cancelacion == MotivoCancelacion.DONANTE


@then('el cupo se libera reabriendo la necesidad a estado "activa"')
def verificar_necesidad_reabierta(db, contexto):
    db.expire_all()
    need_db = db.get(Need, contexto["need_id"])
    assert need_db.cantidad_comprometida == 0
    assert need_db.estado == NeedStatus.ACTIVA


@then("el sistema rechaza la cancelación por no encontrarlo")
def verificar_404(respuesta):
    assert respuesta.status_code == 404


@then('el aporte ajeno permanece en estado "pendiente"')
def verificar_ajeno_pendiente(db, contexto):
    db.expire_all()
    assert db.get(Donation, contexto["donation_id"]).estado == DonationStatus.PENDIENTE


@then("el sistema rechaza la cancelación por conflicto")
def verificar_409(respuesta):
    assert respuesta.status_code == 409


@then('el aporte permanece en estado "recibido"')
def verificar_permanece_recibido(db, contexto):
    db.expire_all()
    assert db.get(Donation, contexto["donation_id"]).estado == DonationStatus.RECIBIDO

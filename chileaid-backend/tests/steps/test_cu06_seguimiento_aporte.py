from datetime import datetime, timedelta, timezone

from pytest_bdd import given, scenarios, then, when

from app.models import (
    Donation,
    DonationItem,
    DonationStatus,
    OrganizationStatus,
    UserRole,
)

scenarios("../features/cu06_seguimiento_aporte.feature")


@given(
    'un donante con aportes en estado "pendiente" y "recibido"',
    target_fixture="contexto",
)
def donante_con_aportes(
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    u_org = crear_usuario("org-cu06@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(
        u_org, nombre="Org Seguimiento", estado=OrganizationStatus.ACTIVA
    )
    centro = crear_centro(org, nombre="Centro Seguimiento")
    insumo = crear_insumo(nombre="Agua CU06", unidad="litros")
    need = crear_necesidad(centro, insumo, cantidad_requerida=20)

    donante = crear_usuario("donor-cu06@prueba.cl", role=UserRole.DONOR)
    otro_donante = crear_usuario("otro-cu06@prueba.cl", role=UserRole.DONOR)

    ahora = datetime.now(timezone.utc)
    d_antigua = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-00000001",
        estado=DonationStatus.RECIBIDO,
        created_at=ahora - timedelta(hours=2),
        confirmado_at=ahora - timedelta(hours=1),
    )
    d_antigua.items = [DonationItem(need_id=need.id, cantidad=5)]

    d_reciente = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-00000002",
        estado=DonationStatus.PENDIENTE,
        created_at=ahora,
    )
    d_reciente.items = [DonationItem(need_id=need.id, cantidad=3)]

    d_ajena = Donation(
        donor_id=otro_donante.id,
        codigo_seguimiento="CA-99999999",
        estado=DonationStatus.PENDIENTE,
    )
    d_ajena.items = [DonationItem(need_id=need.id, cantidad=2)]

    db.add_all([d_antigua, d_reciente, d_ajena])
    db.commit()

    return {"headers": autenticar("donor-cu06@prueba.cl")}


@given("una organización con sesión iniciada", target_fixture="contexto")
def org_autenticada(crear_usuario, crear_organizacion, autenticar):
    u_org = crear_usuario("org-denegado-cu06@prueba.cl", role=UserRole.ORG)
    crear_organizacion(u_org, estado=OrganizationStatus.ACTIVA)
    return {"headers": autenticar("org-denegado-cu06@prueba.cl")}


@given("un donante con sesión iniciada sin aportes", target_fixture="contexto")
def donante_sin_aportes(crear_usuario, autenticar):
    crear_usuario("vacio-cu06@prueba.cl", role=UserRole.DONOR)
    return {"headers": autenticar("vacio-cu06@prueba.cl")}


@when("consulta el seguimiento de sus aportes", target_fixture="respuesta")
@when("intenta consultar el seguimiento de aportes de donante", target_fixture="respuesta")
def consultar_seguimiento(client, contexto):
    return client.get("/donations", headers=contexto["headers"])


@then("visualiza sus 2 aportes ordenados del más reciente al más antiguo")
def verificar_orden_y_cantidad(respuesta):
    assert respuesta.status_code == 200
    body = respuesta.json()
    assert body["total"] == 2
    assert [d["codigoSeguimiento"] for d in body["items"]] == [
        "CA-00000002",
        "CA-00000001",
    ]
    assert [d["estado"] for d in body["items"]] == ["pendiente", "recibido"]


@then("cada aporte incluye su código de seguimiento, destino y detalle de insumos")
def verificar_campos_detalle(respuesta):
    for donacion in respuesta.json()["items"]:
        assert donacion["codigoSeguimiento"].startswith("CA-")
        item = donacion["items"][0]
        assert item["insumoNombre"] == "Agua CU06"
        assert item["centroNombre"] == "Centro Seguimiento"
        assert item["organizacionNombre"] == "Org Seguimiento"
        assert item["cantidad"] > 0


@then("el sistema rechaza el acceso por falta de permisos")
def verificar_rechazo_403(respuesta):
    assert respuesta.status_code == 403


@then("recibe un listado vacío con total 0")
def verificar_vacio(respuesta):
    assert respuesta.status_code == 200
    assert respuesta.json()["total"] == 0
    assert respuesta.json()["items"] == []

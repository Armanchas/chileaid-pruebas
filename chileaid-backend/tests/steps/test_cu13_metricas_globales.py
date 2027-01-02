from datetime import date, datetime, timedelta, timezone

from pytest_bdd import given, parsers, scenarios, then, when

from app.models import (
    ActivityLog,
    ActivityType,
    DistributionLot,
    Donation,
    DonationStatus,
    LotSalida,
    OrganizationStatus,
    UserRole,
)
from tests.cu01_helpers import datos_registro

scenarios("../features/cu13_metricas_globales.feature")


@given("un administrador con sesión iniciada", target_fixture="headers_admin")
def admin_autenticado(crear_usuario, autenticar):
    crear_usuario("admin-cu13@prueba.cl", role=UserRole.ADMIN)
    return autenticar("admin-cu13@prueba.cl")


@given(
    "una plataforma con una organización activa, una pendiente y un centro operativo",
    target_fixture="centro",
)
def plataforma_base(crear_usuario, crear_organizacion, crear_centro, crear_emergencia):
    activa = crear_organizacion(crear_usuario("activa-cu13@prueba.cl", role=UserRole.ORG))
    crear_organizacion(
        crear_usuario("pendiente-cu13@prueba.cl", role=UserRole.ORG),
        nombre="Organización pendiente",
        estado=OrganizationStatus.PENDIENTE,
    )
    return crear_centro(activa, emergency_id=crear_emergencia().id)


@given("un aporte vigente, un aporte cancelado y un lote de distribución")
def aportes_y_lote(db, crear_usuario, crear_insumo, centro):
    donante = crear_usuario("donante-cu13@prueba.cl")
    for codigo, estado in (("CA-VIGENTE1", DonationStatus.PENDIENTE), ("CA-CANCELA1", DonationStatus.CANCELADA)):
        db.add(Donation(donor_id=donante.id, codigo_seguimiento=codigo, estado=estado))
    db.add(
        DistributionLot(
            center_id=centro.id,
            insumo_id=crear_insumo().id,
            cantidad=5,
            tipo=LotSalida.ENVIADO_A_TERRENO,
            destino="Sector Penco",
            fecha=date.today(),
        )
    )
    db.commit()


@given("una organización registrada ayer y otra aprobada hoy")
def eventos_de_actividad(db):
    ahora = datetime.now(timezone.utc)
    db.add_all(
        [
            ActivityLog(
                tipo=ActivityType.ORG_REGISTRADA,
                descripcion="Fundación Norte se registró",
                created_at=ahora - timedelta(days=1),
            ),
            ActivityLog(
                tipo=ActivityType.ORG_APROBADA,
                descripcion="Fundación Sur fue aprobada",
                created_at=ahora,
            ),
        ]
    )
    db.commit()


@given(
    parsers.parse('un usuario con sesión iniciada como "{rol}"'),
    target_fixture="headers_usuario",
)
def usuario_con_rol(crear_usuario, crear_organizacion, autenticar, rol):
    usuario = crear_usuario(f"{rol}-cu13@prueba.cl", role=UserRole(rol))
    if usuario.role == UserRole.ORG:
        crear_organizacion(usuario)
    return autenticar(f"{rol}-cu13@prueba.cl")


@when("el administrador consulta el panel principal", target_fixture="panel")
def consultar_panel(client, headers_admin):
    metricas = client.get("/admin/stats", headers=headers_admin)
    actividad = client.get("/admin/activity", headers=headers_admin)
    assert metricas.status_code == 200
    assert actividad.status_code == 200
    return {"metricas": metricas.json(), "actividad": actividad.json()}


@when("intenta consultar el panel principal", target_fixture="respuestas")
def consultar_sin_permiso(client, headers_usuario):
    return [
        client.get("/admin/stats", headers=headers_usuario),
        client.get("/admin/activity", headers=headers_usuario),
    ]


@when("una organización nueva se registra")
def registrar_organizacion(client):
    respuesta = client.post("/auth/register/org", json=datos_registro(email="nueva-cu13@prueba.cl"))
    assert respuesta.status_code == 201, respuesta.text


@then("el panel muestra las métricas:")
def metricas_esperadas(panel, datatable):
    _, *filas = datatable
    assert panel["metricas"] == {metrica: int(valor) for metrica, valor in filas}


@then(parsers.parse('el feed de actividad muestra primero "{primero}" y después "{segundo}"'))
def orden_del_feed(panel, primero, segundo):
    assert [e["tipo"] for e in panel["actividad"]] == [primero, segundo]


@then("el sistema le niega el acceso")
def acceso_negado(respuestas):
    assert [r.status_code for r in respuestas] == [403, 403]


@then("todas las métricas están en cero")
def metricas_en_cero(panel):
    assert set(panel["metricas"].values()) == {0}


@then("el feed de actividad está vacío")
def feed_vacio(panel):
    assert panel["actividad"] == []


@then(parsers.parse('el feed de actividad muestra un solo evento "{tipo}"'))
def un_evento(panel, tipo):
    assert [e["tipo"] for e in panel["actividad"]] == [tipo]


@then(parsers.parse("el panel muestra {cantidad:d} organización pendiente"))
def pendientes(panel, cantidad):
    assert panel["metricas"]["organizacionesPendientes"] == cantidad

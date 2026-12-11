from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import func, select

from app.models import Center, Emergency, EmergencyStatus, UserRole

scenarios("../features/cu19_gestionar_emergencias.feature")


@given("un administrador con sesión iniciada", target_fixture="headers_admin")
def admin_autenticado(crear_usuario, autenticar):
    crear_usuario("admin-cu19@prueba.cl", role=UserRole.ADMIN)
    return autenticar("admin-cu19@prueba.cl")


@given("una emergencia activa con un centro vinculado", target_fixture="emergencia_con_centro")
def emergencia_activa_con_centro(
    crear_usuario, crear_organizacion, crear_emergencia, crear_centro
):
    u_org = crear_usuario("org-cu19@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u_org, nombre="Org Emergencia")
    emergencia = crear_emergencia(nombre="Terremoto Sur", estado=EmergencyStatus.ACTIVA)
    centro = crear_centro(org, nombre="Centro Sur", emergency_id=emergencia.id)
    return {"emergencia": emergencia, "centro": centro}


@when(
    parsers.parse(
        'crea una emergencia de tipo "{tipo}" llamada "{nombre}" en "{zona}"'
    ),
    target_fixture="respuesta",
)
def crear_emergencia_valida(client, headers_admin, tipo, nombre, zona):
    return client.post(
        "/admin/emergencies",
        headers=headers_admin,
        json={
            "nombre": nombre,
            "tipo": tipo,
            "zona": zona,
            "fechaInicio": "2026-07-05",
        },
    )


@when(
    parsers.parse('intenta crear una emergencia con tipo inválido "{tipo}"'),
    target_fixture="respuesta",
)
def crear_emergencia_invalida(client, headers_admin, tipo):
    return client.post(
        "/admin/emergencies",
        headers=headers_admin,
        json={
            "nombre": "Emergencia Inválida",
            "tipo": tipo,
            "zona": "Valparaíso",
            "fechaInicio": "2026-07-05",
        },
    )


@when("cierra la emergencia por primera vez", target_fixture="respuesta_cierre")
def cerrar_primera_vez(client, headers_admin, emergencia_con_centro):
    emergencia_id = emergencia_con_centro["emergencia"].id
    return client.post(f"/admin/emergencies/{emergencia_id}/close", headers=headers_admin)


@when("intenta cerrar la misma emergencia por segunda vez", target_fixture="respuesta_segundo_cierre")
def cerrar_segunda_vez(client, headers_admin, emergencia_con_centro):
    emergencia_id = emergencia_con_centro["emergencia"].id
    return client.post(f"/admin/emergencies/{emergencia_id}/close", headers=headers_admin)


@then(parsers.parse('el sistema la registra en estado "{estado}" sin centros vinculados'))
def verificar_emergencia_creada(client, headers_admin, respuesta, estado):
    assert respuesta.status_code == 201, respuesta.text
    data = respuesta.json()
    assert data["estado"] == estado
    assert data["totalCentros"] == 0
    assert data["cobertura"] == 0

    listado_admin = client.get("/admin/emergencies", headers=headers_admin)
    assert listado_admin.status_code == 200
    assert any(e["id"] == data["id"] for e in listado_admin.json())


@then("la emergencia aparece en el listado público de emergencias activas")
def verificar_en_listado_publico(client, respuesta):
    creada_id = respuesta.json()["id"]
    publico = client.get("/emergencies")
    assert publico.status_code == 200
    assert any(e["id"] == creada_id for e in publico.json())


@then("el sistema rechaza la creación por validación")
def verificar_rechazo_422(respuesta):
    assert respuesta.status_code == 422


@then("no queda ninguna emergencia registrada")
def verificar_sin_emergencias(db):
    assert db.scalar(select(func.count()).select_from(Emergency)) == 0


@then(parsers.parse('la emergencia pasa a estado "{estado}" conservando su centro vinculado'))
def verificar_cierre_y_vinculo(db, respuesta_cierre, emergencia_con_centro, estado):
    assert respuesta_cierre.status_code == 200, respuesta_cierre.text
    assert respuesta_cierre.json()["estado"] == estado
    assert respuesta_cierre.json()["totalCentros"] == 1

    db.expire_all()
    centro_db = db.get(Center, emergencia_con_centro["centro"].id)
    assert centro_db.emergency_id == emergencia_con_centro["emergencia"].id


@then("deja de aparecer en el listado público de emergencias activas")
def verificar_fuera_de_publico(client, emergencia_con_centro):
    cerrada_id = str(emergencia_con_centro["emergencia"].id)
    publico = client.get("/emergencies")
    assert publico.status_code == 200
    assert all(e["id"] != cerrada_id for e in publico.json())


@then("el sistema rechaza el segundo cierre por conflicto")
def verificar_conflicto_409(respuesta_segundo_cierre):
    assert respuesta_segundo_cierre.status_code == 409

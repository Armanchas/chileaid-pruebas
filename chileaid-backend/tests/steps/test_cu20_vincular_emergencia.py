from pytest_bdd import given, scenarios, then, when

from app.models import (
    Center,
    EmergencyStatus,
    OrganizationStatus,
    UserRole,
)

scenarios("../features/cu20_vincular_emergencia.feature")


def _payload_centro(centro, emergency_id):
    return {
        "nombre": centro.nombre,
        "direccion": centro.direccion,
        "zona": centro.zona,
        "horarioAtencion": centro.horario_atencion,
        "latitud": float(centro.latitud),
        "longitud": float(centro.longitud),
        "emergencyId": str(emergency_id) if emergency_id else None,
    }


@given(
    "una organización activa con centro sin emergencia y una emergencia activa",
    target_fixture="contexto",
)
def org_con_centro_y_emergencia_activa(
    crear_usuario, crear_organizacion, crear_centro, crear_emergencia, autenticar
):
    u = crear_usuario("org-cu20a@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u, nombre="Org CU20 A", estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(
        org, nombre="Centro CU20 A", latitud=-36.82, longitud=-73.04
    )
    emergencia = crear_emergencia(nombre="Incendio CU20", estado=EmergencyStatus.ACTIVA)
    return {
        "headers": autenticar("org-cu20a@prueba.cl"),
        "centro": centro,
        "emergencia": emergencia,
    }


@given(
    "una organización activa con centro sin emergencia y una emergencia cerrada",
    target_fixture="contexto",
)
def org_con_centro_y_emergencia_cerrada(
    crear_usuario, crear_organizacion, crear_centro, crear_emergencia, autenticar
):
    u = crear_usuario("org-cu20b@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u, nombre="Org CU20 B", estado=OrganizationStatus.ACTIVA)
    centro = crear_centro(
        org, nombre="Centro CU20 B", latitud=-36.82, longitud=-73.04
    )
    emergencia = crear_emergencia(nombre="Cerrada CU20", estado=EmergencyStatus.CERRADA)
    return {
        "headers": autenticar("org-cu20b@prueba.cl"),
        "centro": centro,
        "emergencia": emergencia,
    }


@given(
    "una organización activa con centro vinculado a una emergencia activa",
    target_fixture="contexto",
)
def org_con_centro_vinculado(
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_emergencia,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    u = crear_usuario("org-cu20c@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(u, nombre="Org CU20 C", estado=OrganizationStatus.ACTIVA)
    emergencia = crear_emergencia(nombre="Activa CU20 C", estado=EmergencyStatus.ACTIVA)
    centro = crear_centro(
        org,
        nombre="Centro CU20 C",
        latitud=-36.82,
        longitud=-73.04,
        emergency_id=emergencia.id,
    )
    insumo = crear_insumo(nombre="Agua CU20", unidad="litros")
    crear_necesidad(centro, insumo, cantidad_requerida=10)
    return {
        "headers": autenticar("org-cu20c@prueba.cl"),
        "centro": centro,
        "emergencia": emergencia,
    }


@when("vincula su centro a la emergencia activa", target_fixture="respuesta")
@when("intenta vincular su centro a la emergencia cerrada", target_fixture="respuesta")
def vincular_centro(client, contexto):
    return client.put(
        "/org/center",
        headers=contexto["headers"],
        json=_payload_centro(contexto["centro"], contexto["emergencia"].id),
    )


@when("desvincula su centro de la emergencia", target_fixture="respuesta")
def desvincular_centro(client, contexto):
    return client.put(
        "/org/center",
        headers=contexto["headers"],
        json=_payload_centro(contexto["centro"], None),
    )


@then("el centro queda asociado a la emergencia")
def verificar_vinculo(db, respuesta, contexto):
    assert respuesta.status_code == 200
    assert respuesta.json()["emergencia"]["id"] == str(contexto["emergencia"].id)
    db.expire_all()
    assert db.get(Center, contexto["centro"].id).emergency_id == contexto["emergencia"].id


@then("la emergencia incrementa su total de centros vinculados a 1")
def verificar_total_1(client, contexto):
    emergencias = client.get("/emergencies").json()
    match = next(e for e in emergencias if e["id"] == str(contexto["emergencia"].id))
    assert match["totalCentros"] == 1


@then("el sistema rechaza la vinculación por estar cerrada")
def verificar_rechazo_cerrada(respuesta):
    assert respuesta.status_code == 422


@then("el centro permanece sin emergencia asociada")
def verificar_sin_emergencia(db, contexto):
    db.expire_all()
    assert db.get(Center, contexto["centro"].id).emergency_id is None


@then("el centro queda sin emergencia asociada conservando sus datos")
def verificar_desvinculado_con_datos(db, respuesta, contexto):
    assert respuesta.status_code == 200
    body = respuesta.json()
    assert body["emergencia"] is None
    assert len(body["necesidades"]) == 1
    db.expire_all()
    assert db.get(Center, contexto["centro"].id).emergency_id is None


@then("la emergencia pasa a tener 0 centros vinculados")
def verificar_total_0(client, contexto):
    emergencias = client.get("/emergencies").json()
    match = next(e for e in emergencias if e["id"] == str(contexto["emergencia"].id))
    assert match["totalCentros"] == 0

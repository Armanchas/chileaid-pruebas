from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import select

from app.models import Insumo, Need, NeedStatus, OrganizationStatus, UserRole

scenarios("../features/cu03_gestionar_necesidades.feature")


def _insumo(db, nombre):
    return db.scalar(select(Insumo).where(Insumo.nombre == nombre))


@given(
    "una organización activa con sesión iniciada y un centro registrado",
    target_fixture="org",
)
def org_con_centro(crear_usuario, crear_organizacion, crear_centro, autenticar):
    usuario = crear_usuario("bomberos-cu03@prueba.cl", role=UserRole.ORG)
    organizacion = crear_organizacion(
        usuario, nombre="Bomberos Los Ángeles", estado=OrganizationStatus.ACTIVA
    )
    centro = crear_centro(organizacion, nombre="Centro Los Ángeles")
    return {"headers": autenticar("bomberos-cu03@prueba.cl"), "centro": centro}


@given(parsers.parse('el insumo "{nombre}" del catálogo sin necesidad activa en el centro'))
def insumo_sin_necesidad(crear_insumo, nombre):
    crear_insumo(nombre)


@given(parsers.parse('el insumo "{nombre}" con una necesidad activa en el centro'))
def insumo_con_necesidad(crear_insumo, crear_necesidad, org, nombre):
    crear_necesidad(org["centro"], crear_insumo(nombre), cantidad_requerida=500)


@given(
    parsers.parse(
        'una necesidad de "{nombre}" con {requerida:d} unidades requeridas '
        "y {comprometida:d} comprometidas"
    ),
    target_fixture="necesidad",
)
def necesidad_con_compromiso(
    crear_insumo, crear_necesidad, org, nombre, requerida, comprometida
):
    return crear_necesidad(
        org["centro"],
        crear_insumo(nombre),
        cantidad_requerida=requerida,
        cantidad_comprometida=comprometida,
    )


@when(
    parsers.parse(
        'crea una necesidad de "{nombre}" por {cantidad:d} unidades con urgencia "{urgencia}"'
    ),
    target_fixture="respuesta",
)
@when(
    parsers.parse(
        'intenta crear una necesidad de "{nombre}" por {cantidad:d} unidades '
        'con urgencia "{urgencia}"'
    ),
    target_fixture="respuesta",
)
def crear_necesidad_api(client, db, org, nombre, cantidad, urgencia):
    return client.post(
        "/org/needs",
        headers=org["headers"],
        json={
            "insumoId": str(_insumo(db, nombre).id),
            "cantidadRequerida": cantidad,
            "urgencia": urgencia,
        },
    )


@when(
    parsers.parse("cambia la cantidad requerida a {cantidad:d}"),
    target_fixture="respuesta",
)
def editar_meta(client, org, necesidad, cantidad):
    return client.put(
        f"/org/needs/{necesidad.id}",
        headers=org["headers"],
        json={"cantidadRequerida": cantidad, "urgencia": "media"},
    )


@then(
    parsers.parse(
        'el sistema la registra en estado "{estado}" sin compromisos y con cobertura {cobertura:d}'
    )
)
def necesidad_registrada(respuesta, estado, cobertura):
    assert respuesta.status_code == 201, respuesta.text
    data = respuesta.json()
    assert data["estado"] == estado
    assert data["cantidadComprometida"] == 0
    assert data["cantidadRecibida"] == 0
    assert data["cobertura"] == cobertura


@then(parsers.parse('la necesidad de "{nombre}" aparece en la consulta pública del centro'))
def visible_en_consulta_publica(client, org, nombre):
    respuesta = client.get(f"/centers/{org['centro'].id}/needs")
    assert respuesta.status_code == 200
    assert nombre in [n["insumo"]["nombre"] for n in respuesta.json()]


@then("el sistema rechaza la creación por conflicto")
def creacion_rechazada(respuesta):
    assert respuesta.status_code == 409
    assert "edítala" in respuesta.json()["detail"]


@then(parsers.parse('el centro mantiene una sola necesidad activa de "{nombre}"'))
def una_sola_activa(db, org, nombre):
    activas = db.scalars(
        select(Need).where(
            Need.center_id == org["centro"].id,
            Need.insumo_id == _insumo(db, nombre).id,
            Need.estado == NeedStatus.ACTIVA,
        )
    ).all()
    assert len(activas) == 1


@then(
    parsers.parse(
        'el sistema acepta el cambio con cobertura {cobertura:d} y la necesidad sigue "{estado}"'
    )
)
def cambio_aceptado(respuesta, cobertura, estado):
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["cobertura"] == cobertura
    assert respuesta.json()["estado"] == estado


@then(parsers.parse("el sistema rechaza el cambio indicando el mínimo de {minimo:d}"))
def cambio_rechazado(respuesta, minimo):
    assert respuesta.status_code == 422
    assert f"({minimo})" in respuesta.json()["detail"]


@then(parsers.parse("la necesidad conserva {requerida:d} unidades requeridas"))
def meta_conservada(db, necesidad, requerida):
    db.expire_all()
    assert db.get(Need, necesidad.id).cantidad_requerida == requerida

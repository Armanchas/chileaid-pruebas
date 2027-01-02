from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import func, select

from app.models import Insumo, UserRole

scenarios("../features/cu12_catalogo_insumos.feature")


@given("un administrador con sesión iniciada", target_fixture="headers_admin")
def admin_autenticado(crear_usuario, autenticar):
    crear_usuario("admin-cu12@prueba.cl", role=UserRole.ADMIN)
    return autenticar("admin-cu12@prueba.cl")


@given(parsers.parse('el catálogo tiene el insumo activo "{nombre}"'))
def insumo_activo(crear_insumo, nombre):
    crear_insumo(nombre=nombre)


@given(
    parsers.parse('el insumo "{nombre}" está en una necesidad activa de una organización'),
    target_fixture="contexto",
)
def insumo_en_uso(
    crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad, autenticar, nombre
):
    organizacion = crear_organizacion(crear_usuario("org-cu12@prueba.cl", role=UserRole.ORG))
    insumo = crear_insumo(nombre=nombre, unidad="unidades")
    necesidad = crear_necesidad(crear_centro(organizacion), insumo)
    return {
        "insumo_id": str(insumo.id),
        "necesidad_id": str(necesidad.id),
        "headers_org": autenticar("org-cu12@prueba.cl"),
    }


@when(
    parsers.parse('crea el insumo "{nombre}" de categoría "{categoria}" con unidad "{unidad}"'),
    target_fixture="respuesta",
)
def crear_insumo_api(client, headers_admin, nombre, categoria, unidad):
    return client.post(
        "/admin/catalog",
        headers=headers_admin,
        json={"nombre": nombre, "categoria": categoria, "unidad": unidad},
    )


@when("intenta dar de baja el insumo", target_fixture="respuesta")
def dar_de_baja(client, headers_admin, contexto):
    return client.delete(f"/admin/catalog/{contexto['insumo_id']}", headers=headers_admin)


@when("la organización cierra su necesidad y el administrador da de baja el insumo")
def cerrar_y_dar_de_baja(client, headers_admin, contexto):
    cierre = client.patch(
        f"/org/needs/{contexto['necesidad_id']}/cerrar", headers=contexto["headers_org"]
    )
    assert cierre.status_code == 200, cierre.text
    baja = client.delete(f"/admin/catalog/{contexto['insumo_id']}", headers=headers_admin)
    assert baja.status_code == 200, baja.text


@then(parsers.parse('el insumo "{nombre}" queda activo en el catálogo'))
def insumo_en_catalogo(client, headers_admin, respuesta, nombre):
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["activo"] is True
    catalogo = client.get("/admin/catalog", headers=headers_admin).json()
    assert [i["nombre"] for i in catalogo] == [nombre]


@then(parsers.parse('una organización puede elegir "{nombre}" al publicar una necesidad'))
def visible_para_organizacion(client, crear_usuario, crear_organizacion, autenticar, nombre):
    crear_organizacion(crear_usuario("org-catalogo@prueba.cl", role=UserRole.ORG))
    insumos = client.get(
        "/org/catalog/insumos", headers=autenticar("org-catalogo@prueba.cl")
    ).json()
    assert nombre in [i["nombre"] for i in insumos]


@then("el sistema rechaza el alta por duplicado")
def alta_duplicada(respuesta):
    assert respuesta.status_code == 409
    assert "Ya existe" in respuesta.json()["detail"]


@then(parsers.parse('el catálogo sigue con un solo insumo llamado "{nombre}"'))
def un_solo_insumo(db, nombre):
    total = db.scalar(
        select(func.count()).select_from(Insumo).where(func.lower(Insumo.nombre) == nombre.lower())
    )
    assert total == 1


@then("el sistema rechaza la baja por conflicto")
def baja_rechazada(respuesta):
    assert respuesta.status_code == 409


@then("el insumo ya no aparece en el catálogo")
def fuera_del_catalogo(client, headers_admin):
    assert client.get("/admin/catalog", headers=headers_admin).json() == []


@then(parsers.parse('el insumo se reactiva con el mismo identificador y unidad "{unidad}"'))
def insumo_reactivado(respuesta, contexto, unidad):
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["id"] == contexto["insumo_id"]
    assert respuesta.json()["unidad"] == unidad
    assert respuesta.json()["activo"] is True

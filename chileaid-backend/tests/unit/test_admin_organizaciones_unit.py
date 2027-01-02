import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models import (
    ActivityLog,
    ActivityType,
    DocumentType,
    OrganizationDocument,
    OrganizationStatus,
    UserRole,
)
from app.services.admin_service import (
    approve_org,
    count_orgs_by_estado,
    deactivate_org,
    list_orgs,
    reactivate_org,
    reject_org,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def nueva_org(crear_usuario, crear_organizacion):
    contador = iter(range(1, 100))

    def _crear(estado=OrganizationStatus.PENDIENTE, **datos):
        n = next(contador)
        usuario = crear_usuario(f"org{n}@prueba.cl", role=UserRole.ORG)
        return crear_organizacion(
            usuario, nombre=f"Organización {n}", estado=estado, **datos
        )

    return _crear


def actividades(db):
    return db.scalars(select(ActivityLog)).all()


def test_list_orgs_sin_filtro_devuelve_todas_y_el_total(db, nueva_org):
    nueva_org(OrganizationStatus.PENDIENTE)
    nueva_org(OrganizationStatus.ACTIVA)
    nueva_org(OrganizationStatus.RECHAZADA)

    items, total = list_orgs(db)

    assert total == 3
    assert len(items) == 3


def test_list_orgs_filtra_por_estado(db, nueva_org):
    pendiente = nueva_org(OrganizationStatus.PENDIENTE)
    nueva_org(OrganizationStatus.ACTIVA)

    items, total = list_orgs(db, estado="pendiente")

    assert total == 1
    assert [o.id for o in items] == [str(pendiente.id)]
    assert items[0].estado == "pendiente"


def test_list_orgs_con_estado_desconocido_no_filtra(db, nueva_org):
    nueva_org(OrganizationStatus.PENDIENTE)
    nueva_org(OrganizationStatus.ACTIVA)

    _, total = list_orgs(db, estado="no-existe")

    assert total == 2


def test_list_orgs_pagina_sin_cambiar_el_total(db, nueva_org):
    for _ in range(3):
        nueva_org()

    items, total = list_orgs(db, limit=2, offset=2)

    assert total == 3
    assert len(items) == 1


def test_list_orgs_usa_el_primer_documento_como_documentacion(db, nueva_org):
    con_doc = nueva_org(region="Biobío", rut="76.123.456-7")
    db.add(
        OrganizationDocument(
            organization_id=con_doc.id,
            nombre_archivo="estatutos.pdf",
            ruta="orgs/estatutos.pdf",
            tipo=DocumentType.PDF,
        )
    )
    db.commit()
    nueva_org()

    items, _ = list_orgs(db)
    por_id = {o.id: o for o in items}

    dto = por_id[str(con_doc.id)]
    assert dto.documentacion == "estatutos.pdf"
    assert dto.email == con_doc.user.email
    assert dto.region == "Biobío"
    assert dto.tipo == con_doc.tipo_centro.value
    assert [o.documentacion for o in items if o.id != str(con_doc.id)] == [""]


def test_count_orgs_by_estado_incluye_estados_vacios_y_total(db, nueva_org):
    nueva_org(OrganizationStatus.PENDIENTE)
    nueva_org(OrganizationStatus.PENDIENTE)
    nueva_org(OrganizationStatus.ACTIVA)

    conteo = count_orgs_by_estado(db)

    assert conteo["pendiente"] == 2
    assert conteo["activa"] == 1
    assert conteo["rechazada"] == 0
    assert conteo["inactiva"] == 0
    assert conteo["todas"] == 3


def test_count_orgs_by_estado_sin_organizaciones(db):
    conteo = count_orgs_by_estado(db)

    assert conteo["todas"] == 0
    assert set(conteo) == {e.value for e in OrganizationStatus} | {"todas"}


def test_approve_org_activa_y_registra_actividad(db, nueva_org):
    org = nueva_org(OrganizationStatus.PENDIENTE)

    approve_org(db, org.id)

    db.refresh(org)
    assert org.estado == OrganizationStatus.ACTIVA
    [evento] = actividades(db)
    assert evento.tipo == ActivityType.ORG_APROBADA
    assert evento.organization_id == org.id


def test_reject_org_guarda_motivo_y_registra_actividad(db, nueva_org):
    org = nueva_org(OrganizationStatus.PENDIENTE)

    reject_org(db, org.id, "Documentación ilegible")

    db.refresh(org)
    assert org.estado == OrganizationStatus.RECHAZADA
    assert org.motivo_rechazo == "Documentación ilegible"
    [evento] = actividades(db)
    assert evento.tipo == ActivityType.ORG_RECHAZADA


@pytest.mark.parametrize("accion", [approve_org, lambda db, i: reject_org(db, i, None)])
@pytest.mark.parametrize(
    "estado",
    [OrganizationStatus.ACTIVA, OrganizationStatus.RECHAZADA, OrganizationStatus.INACTIVA],
)
def test_aprobar_o_rechazar_una_org_no_pendiente_da_409_sin_actividad(
    db, nueva_org, accion, estado
):
    org = nueva_org(estado)

    with pytest.raises(HTTPException) as exc:
        accion(db, org.id)

    assert exc.value.status_code == 409
    db.refresh(org)
    assert org.estado == estado
    assert actividades(db) == []


def test_deactivate_y_reactivate_org(db, nueva_org):
    org = nueva_org(OrganizationStatus.ACTIVA)

    deactivate_org(db, org.id)
    db.refresh(org)
    assert org.estado == OrganizationStatus.INACTIVA

    reactivate_org(db, org.id)
    db.refresh(org)
    assert org.estado == OrganizationStatus.ACTIVA


@pytest.mark.parametrize(
    "estado", [OrganizationStatus.PENDIENTE, OrganizationStatus.INACTIVA]
)
def test_deactivate_org_que_no_esta_activa_da_409(db, nueva_org, estado):
    org = nueva_org(estado)

    with pytest.raises(HTTPException) as exc:
        deactivate_org(db, org.id)

    assert exc.value.status_code == 409


@pytest.mark.parametrize(
    "estado", [OrganizationStatus.PENDIENTE, OrganizationStatus.ACTIVA]
)
def test_reactivate_org_que_no_esta_inactiva_da_409(db, nueva_org, estado):
    org = nueva_org(estado)

    with pytest.raises(HTTPException) as exc:
        reactivate_org(db, org.id)

    assert exc.value.status_code == 409


@pytest.mark.parametrize(
    "accion",
    [
        approve_org,
        lambda db, i: reject_org(db, i, "motivo"),
        deactivate_org,
        reactivate_org,
    ],
)
def test_transicion_sobre_org_inexistente_da_404(db, accion):
    with pytest.raises(HTTPException) as exc:
        accion(db, uuid.uuid4())

    assert exc.value.status_code == 404

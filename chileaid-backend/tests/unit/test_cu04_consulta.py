import uuid

import pytest
from fastapi import HTTPException

from app.models import NeedStatus, TipoCentro, Urgencia, UserRole
from app.schemas.center import CenterDTO
from app.services.center_service import (
    filter_centers,
    get_center_detail,
    list_active_needs_for_center,
    list_centers,
)

pytestmark = pytest.mark.unit


def _centro(nombre, **datos):
    base = {
        "id": str(uuid.uuid4()),
        "nombre": nombre,
        "organizacion": "Org",
        "zona": "Los Ángeles",
        "region": "Bío Bío",
        "cobertura": 50,
        "estado": "en_capacidad",
        "emergenciaId": None,
        "tipoEmergencia": None,
        "emergenciaNombre": None,
        "tipoCentro": "centro_acopio",
        "necesidadesUrgentes": [],
        "direccion": "Calle 1",
        "latitud": None,
        "longitud": None,
    }
    return CenterDTO(**{**base, **datos})


@pytest.fixture
def centros():
    return [
        _centro("A", region="Bío Bío", cobertura=60, estado="en_capacidad"),
        _centro("B", region="Bío Bío", cobertura=0, estado="critico", emergenciaId="e1"),
        _centro("C", region="Maule", cobertura=100, estado="cerrado",
                tipoCentro="punto_distribucion"),
    ]


def _nombres(dtos):
    return [d.nombre for d in dtos]


def test_filter_centers_sin_filtros_devuelve_todos(centros):
    assert _nombres(filter_centers(centros)) == ["A", "B", "C"]


def test_filter_centers_combina_region_y_estado(centros):
    assert _nombres(filter_centers(centros, region="Bío Bío")) == ["A", "B"]
    assert _nombres(filter_centers(centros, region="Bío Bío", estado="critico")) == ["B"]


def test_filter_centers_por_tipo_y_emergencia(centros):
    assert _nombres(filter_centers(centros, tipo="punto_distribucion")) == ["C"]
    assert _nombres(filter_centers(centros, emergencia_id="e1")) == ["B"]


def test_filter_centers_sin_coincidencias_devuelve_lista_vacia(centros):
    assert filter_centers(centros, region="Arica y Parinacota", estado="cerrado") == []


def test_filter_centers_ordena_por_cobertura_ascendente(centros):
    assert _nombres(filter_centers(centros, orden="cobertura_asc")) == ["B", "A", "C"]


@pytest.fixture
def centro_bio_bio(crear_usuario, crear_organizacion, crear_centro):
    usuario = crear_usuario("bomberos-cu04@prueba.cl", role=UserRole.ORG)
    organizacion = crear_organizacion(
        usuario,
        nombre="Bomberos Los Ángeles",
        region="Bío Bío",
        contacto_nombre="Ana Pérez",
        telefono="+56911111111",
    )
    return crear_centro(
        organizacion,
        nombre="Centro de Acopio Bomberos Los Ángeles",
        horario_atencion="Lun-Vie 9:00-18:00",
    )


def test_list_centers_filtra_por_region_de_la_organizacion(
    db, centro_bio_bio, crear_usuario, crear_organizacion, crear_centro
):
    otra = crear_organizacion(
        crear_usuario("maule-cu04@prueba.cl", role=UserRole.ORG),
        region="Maule",
        tipo_centro=TipoCentro.PUNTO_DISTRIBUCION,
    )
    crear_centro(otra, nombre="Centro Talca")

    assert _nombres(list_centers(db, region="Bío Bío")) == [centro_bio_bio.nombre]
    assert list_centers(db, region="Arica y Parinacota", estado="cerrado") == []


def test_get_center_detail_incluye_contacto_y_todas_las_necesidades(
    db, centro_bio_bio, crear_insumo, crear_necesidad
):
    crear_necesidad(centro_bio_bio, crear_insumo("Pañales"), urgencia=Urgencia.ALTA)
    crear_necesidad(centro_bio_bio, crear_insumo("Frazadas"), estado=NeedStatus.CERRADA)

    detalle = get_center_detail(db, centro_bio_bio.id)

    assert detalle.region == "Bío Bío"
    assert detalle.horario == "Lun-Vie 9:00-18:00"
    assert detalle.coordinador == "Ana Pérez"
    assert detalle.telefono == "+56911111111"
    assert detalle.emergencia is None
    assert sorted(n.insumo.nombre for n in detalle.necesidades) == ["Frazadas", "Pañales"]
    assert detalle.necesidades_urgentes == ["Pañales"]


def test_get_center_detail_incluye_emergencia_con_agregados(
    db, centro_bio_bio, crear_emergencia
):
    emergencia = crear_emergencia(nombre="Incendio Biobío")
    centro_bio_bio.emergency_id = emergencia.id
    db.merge(centro_bio_bio)
    db.commit()

    detalle = get_center_detail(db, centro_bio_bio.id)

    assert detalle.emergencia.nombre == "Incendio Biobío"
    assert detalle.emergencia.total_centros == 1


def test_get_center_detail_404_si_no_existe(db):
    with pytest.raises(HTTPException) as exc:
        get_center_detail(db, uuid.uuid4())

    assert exc.value.status_code == 404


def test_list_active_needs_solo_devuelve_activas(
    db, centro_bio_bio, crear_insumo, crear_necesidad
):
    crear_necesidad(centro_bio_bio, crear_insumo("Pañales"))
    crear_necesidad(centro_bio_bio, crear_insumo("Frazadas"), estado=NeedStatus.COMPLETADA)

    necesidades = list_active_needs_for_center(db, centro_bio_bio.id)

    assert [n.insumo.nombre for n in necesidades] == ["Pañales"]


def test_list_active_needs_404_si_el_centro_no_existe(db):
    with pytest.raises(HTTPException) as exc:
        list_active_needs_for_center(db, uuid.uuid4())

    assert exc.value.status_code == 404

from unittest.mock import Mock

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.orm import Session

from app.models import Donation, DonationItem, Need, UserRole
from app.services import donation_service

pytestmark = pytest.mark.integracion


@pytest.mark.parametrize("persistente", [True, False])
def test_conflicto_optimista_por_http_no_devuelve_500(
    client, db, crear_usuario, crear_organizacion, crear_centro,
    crear_insumo, crear_necesidad, autenticar, monkeypatch, persistente,
):
    donante = crear_usuario("concurrencia@prueba.cl", nombre="Ana", apellido="Pérez")
    centro = crear_centro(crear_organizacion(crear_usuario("org-concurrencia@prueba.cl", role=UserRole.ORG)))
    necesidad = crear_necesidad(centro, crear_insumo(), cantidad_requerida=10)
    original = donation_service._commit_donation
    intentos = 0

    def confirmar(*args):
        nonlocal intentos
        intentos += 1
        if persistente or intentos == 1:
            raise StaleDataError("UPDATE needs esperaba 1 fila; se encontraron 0")
        return original(*args)

    confirmar_mock = Mock(side_effect=confirmar)
    monkeypatch.setattr(donation_service, "_commit_donation", confirmar_mock)
    respuesta = client.post("/donations", headers=autenticar(donante.email), json={
        "items": [{"needId": str(necesidad.id), "cantidad": 3}],
    })

    assert respuesta.status_code == (409 if persistente else 201), respuesta.text
    db.refresh(necesidad)
    assert necesidad.cantidad_comprometida == (0 if persistente else 3)
    assert db.scalar(select(func.count()).select_from(Donation)) == (0 if persistente else 1)
    assert db.scalar(select(func.count()).select_from(DonationItem)) == (0 if persistente else 1)
    assert confirmar_mock.call_count == (donation_service._MAX_CONCURRENCY_RETRIES if persistente else 2)


def test_colision_real_de_version_revierte_el_aporte_y_responde_409(
    client, db, crear_usuario, crear_organizacion, crear_centro,
    crear_insumo, crear_necesidad, autenticar, monkeypatch,
):
    donante = crear_usuario("colision-real@prueba.cl")
    org = crear_organizacion(crear_usuario("org-real@prueba.cl", role=UserRole.ORG))
    necesidad = crear_necesidad(crear_centro(org), crear_insumo(), cantidad_requerida=100)
    headers = autenticar(donante.email)
    commit_original = Session.commit

    def commit_con_otro_aporte(sesion):
        if any(isinstance(obj, Need) for obj in sesion.dirty):
            with Session(db.get_bind()) as concurrente:
                actual = concurrente.get(Need, necesidad.id)
                actual.cantidad_comprometida += 1
                commit_original(concurrente)
        commit_original(sesion)

    monkeypatch.setattr(Session, "commit", commit_con_otro_aporte)
    monkeypatch.setattr(donation_service, "_MAX_CONCURRENCY_RETRIES", 3)
    respuesta = client.post("/donations", headers=headers, json={
        "items": [{"needId": str(necesidad.id), "cantidad": 10}],
    })

    assert respuesta.status_code == 409, respuesta.text
    db.refresh(necesidad)
    assert necesidad.cantidad_comprometida == 3
    assert db.scalar(select(func.count()).select_from(Donation)) == 0
    assert db.scalar(select(func.count()).select_from(DonationItem)) == 0

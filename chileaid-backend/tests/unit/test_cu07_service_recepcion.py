import pytest
from fastapi import HTTPException
from sqlalchemy.orm.exc import StaleDataError

from app.models import Donation, DonationItem, DonationStatus, UserRole
from app.services import reception_service

pytestmark = pytest.mark.unit


def _crear_donacion(db, donor_id, need, cantidad, codigo, estado=DonationStatus.PENDIENTE, activo=True):
    if estado == DonationStatus.PENDIENTE:
        need.cantidad_comprometida += cantidad
    if estado == DonationStatus.RECIBIDO:
        need.cantidad_comprometida += cantidad
        need.cantidad_recibida += cantidad
    db.add(need)
    db.commit()

    donacion = Donation(
        donor_id=donor_id,
        codigo_seguimiento=codigo,
        estado=estado,
    )
    donacion.items = [DonationItem(need_id=need.id, cantidad=cantidad, activo=activo)]
    db.add(donacion)
    db.commit()
    db.refresh(donacion)
    return donacion


def test_listar_recepciones_sin_centro_devuelve_lista_vacia(db, crear_usuario, crear_organizacion):
    usuario_org = crear_usuario("org-sin-centro@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario_org, nombre="Org sin centro")

    resultado = reception_service.list_pending_receptions(db, org.id)

    assert resultado == []


def test_listar_recepciones_omite_items_inactivos(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    usuario_org = crear_usuario("org-lista@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-lista@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org lista")
    centro = crear_centro(org, nombre="Centro lista")
    insumo = crear_insumo(nombre="Agua lista")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)

    necesidad.cantidad_comprometida = 5
    db.add(necesidad)
    db.commit()
    donacion = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-LISTA-001",
        estado=DonationStatus.PENDIENTE,
    )
    donacion.items = [
        DonationItem(need_id=necesidad.id, cantidad=3, activo=True),
        DonationItem(need_id=necesidad.id, cantidad=2, activo=False),
    ]
    db.add(donacion)
    db.commit()

    resultado = reception_service.list_pending_receptions(db, org.id)

    assert len(resultado) == 1
    assert resultado[0].codigo_seguimiento == "CA-LISTA-001"
    assert len(resultado[0].items) == 1
    assert resultado[0].items[0].cantidad == 3


def test_confirmar_recepcion_exitosa_suma_recibido(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    usuario_org = crear_usuario("org-ok@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-ok@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org ok")
    centro = crear_centro(org, nombre="Centro ok")
    insumo = crear_insumo(nombre="Agua ok")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion(db, donante.id, necesidad, 4, "CA-OK-0001")

    resultado = reception_service.confirm_reception(db, org.id, "CA-OK-0001")

    db.refresh(necesidad)
    assert resultado.success is True
    assert resultado.estado == "recibido"
    assert necesidad.cantidad_recibida == 4


def test_confirmar_recepcion_codigo_inexistente_404(
    db, crear_usuario, crear_organizacion, crear_centro
):
    usuario_org = crear_usuario("org-404@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario_org, nombre="Org 404")
    crear_centro(org, nombre="Centro 404")

    with pytest.raises(HTTPException) as error:
        reception_service.confirm_reception(db, org.id, "CA-NOEXISTE")

    assert error.value.status_code == 404


def test_confirmar_recepcion_de_otro_centro_403(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    usuario_org_a = crear_usuario("org-a@prueba.cl", role=UserRole.ORG)
    usuario_org_b = crear_usuario("org-b@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-403@prueba.cl", role=UserRole.DONOR)
    org_a = crear_organizacion(usuario_org_a, nombre="Org A")
    org_b = crear_organizacion(usuario_org_b, nombre="Org B")
    crear_centro(org_a, nombre="Centro A")
    centro_b = crear_centro(org_b, nombre="Centro B")
    insumo = crear_insumo(nombre="Agua 403")
    necesidad = crear_necesidad(centro_b, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion(db, donante.id, necesidad, 2, "CA-OTRO-001")

    with pytest.raises(HTTPException) as error:
        reception_service.confirm_reception(db, org_a.id, "CA-OTRO-001")

    assert error.value.status_code == 403


def test_confirmar_recepcion_ya_recibida_409(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    usuario_org = crear_usuario("org-rec@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-rec@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org rec")
    centro = crear_centro(org, nombre="Centro rec")
    insumo = crear_insumo(nombre="Agua rec")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion(db, donante.id, necesidad, 2, "CA-REC-001", estado=DonationStatus.RECIBIDO)

    with pytest.raises(HTTPException) as error:
        reception_service.confirm_reception(db, org.id, "CA-REC-001")

    assert error.value.status_code == 409


def test_confirmar_recepcion_cancelada_409(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    usuario_org = crear_usuario("org-can@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-can@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org can")
    centro = crear_centro(org, nombre="Centro can")
    insumo = crear_insumo(nombre="Agua can")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion(db, donante.id, necesidad, 2, "CA-CAN-001", estado=DonationStatus.CANCELADA, activo=False)

    with pytest.raises(HTTPException) as error:
        reception_service.confirm_reception(db, org.id, "CA-CAN-001")

    assert error.value.status_code == 409


def test_confirmar_recepcion_omite_item_inactivo(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad
):
    usuario_org = crear_usuario("org-inac@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-inac@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org inac")
    centro = crear_centro(org, nombre="Centro inac")
    insumo_activo = crear_insumo(nombre="Agua activa")
    insumo_inactivo = crear_insumo(nombre="Agua inactiva")
    need_activa = crear_necesidad(centro, insumo_activo, cantidad_requerida=10, cantidad_comprometida=0)
    need_inactiva = crear_necesidad(centro, insumo_inactivo, cantidad_requerida=10, cantidad_comprometida=0)

    need_activa.cantidad_comprometida = 3
    need_inactiva.cantidad_comprometida = 2
    db.add_all([need_activa, need_inactiva])
    db.commit()

    donacion = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-INAC-001",
        estado=DonationStatus.PENDIENTE,
    )
    donacion.items = [
        DonationItem(need_id=need_activa.id, cantidad=3, activo=True),
        DonationItem(need_id=need_inactiva.id, cantidad=2, activo=False),
    ]
    db.add(donacion)
    db.commit()

    reception_service.confirm_reception(db, org.id, "CA-INAC-001")

    db.refresh(need_activa)
    db.refresh(need_inactiva)
    assert need_activa.cantidad_recibida == 3
    assert need_inactiva.cantidad_recibida == 0


def test_conflicto_concurrencia_al_confirmar_responde_409(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad, monkeypatch
):
    usuario_org = crear_usuario("org-cu07@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-cu07@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org CU07")
    centro = crear_centro(org, nombre="Centro CU07")
    insumo = crear_insumo(nombre="Agua CU07")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion(db, donante.id, necesidad, 3, "CA-CU07-0001")

    def commit_con_conflicto():
        raise StaleDataError("conflicto simulado")

    monkeypatch.setattr(db, "commit", commit_con_conflicto)

    with pytest.raises(HTTPException) as error:
        reception_service.confirm_reception(db, org.id, "CA-CU07-0001")

    assert error.value.status_code == 409


def test_error_no_concurrencia_hace_rollback_y_propaga(
    db, crear_usuario, crear_organizacion, crear_centro, crear_insumo, crear_necesidad, monkeypatch
):
    usuario_org = crear_usuario("org-err@prueba.cl", role=UserRole.ORG)
    donante = crear_usuario("donor-err@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(usuario_org, nombre="Org err")
    centro = crear_centro(org, nombre="Centro err")
    insumo = crear_insumo(nombre="Agua err")
    necesidad = crear_necesidad(centro, insumo, cantidad_requerida=10, cantidad_comprometida=0)
    _crear_donacion(db, donante.id, necesidad, 2, "CA-ERR-001")

    def commit_falla():
        raise RuntimeError("fallo inesperado")

    monkeypatch.setattr(db, "commit", commit_falla)

    with pytest.raises(RuntimeError, match="fallo inesperado"):
        reception_service.confirm_reception(db, org.id, "CA-ERR-001")

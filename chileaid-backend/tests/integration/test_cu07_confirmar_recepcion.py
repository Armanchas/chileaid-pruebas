import pytest

from app.models import (
    Center,
    CenterStatus,
    Donation,
    DonationItem,
    DonationStatus,
    Insumo,
    InsumoCategory,
    Need,
    NeedStatus,
    UserRole,
)

pytestmark = pytest.mark.integracion


def _crear_insumo(db, nombre="Agua"):
    insumo = Insumo(nombre=nombre, categoria=InsumoCategory.AGUA, unidad="litros")
    db.add(insumo)
    db.commit()
    return insumo


def _crear_centro(db, organization_id, nombre="Centro de prueba"):
    centro = Center(
        nombre=nombre,
        organization_id=organization_id,
        zona="Norte",
        direccion="Calle 123",
        estado=CenterStatus.ACTIVO,
    )
    db.add(centro)
    db.commit()
    return centro


def _crear_need(db, center_id, insumo_id, requerida=10, comprometida=0, recibida=0):
    need = Need(
        center_id=center_id,
        insumo_id=insumo_id,
        cantidad_requerida=requerida,
        cantidad_comprometida=comprometida,
        cantidad_recibida=recibida,
        estado=NeedStatus.ACTIVA,
    )
    db.add(need)
    db.commit()
    return need


def _crear_donacion_pendiente(db, donor_id, need, cantidad, codigo, comprometida=True):
    if comprometida:
        need.cantidad_comprometida += cantidad
        db.add(need)
        db.commit()

    donacion = Donation(
        donor_id=donor_id,
        codigo_seguimiento=codigo,
        estado=DonationStatus.PENDIENTE,
    )
    db.add(donacion)
    db.commit()

    item = DonationItem(donation_id=donacion.id, need_id=need.id, cantidad=cantidad, activo=True)
    db.add(item)
    db.commit()
    return donacion


def _crear_org_con_centro(db, crear_usuario, crear_organizacion, sufijo):
    usuario_org = crear_usuario(
        f"org-{sufijo}@test.cl", password="clave-1234", role=UserRole.ORG
    )
    organizacion = crear_organizacion(usuario_org, nombre=f"Org {sufijo}")
    centro = _crear_centro(db, organizacion.id, nombre=f"Centro {sufijo}")
    return usuario_org, organizacion, centro


def test_tc_cu07_01_confirmacion_exitosa_pasa_a_recibida_y_sube_lo_recibido(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """TC-CU07-01: El aporte pasa a \"recibida\" y sube lo recibido."""
    usuario_org, _org, centro = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc01"
    )
    donante = crear_usuario("donante-tc01@test.cl", password="clave-1234", role=UserRole.DONOR)
    insumo = _crear_insumo(db, nombre="Agua TC01")
    need = _crear_need(db, centro.id, insumo.id, requerida=10, comprometida=3, recibida=0)
    donacion = _crear_donacion_pendiente(
        db, donante.id, need, cantidad=3, codigo="CA-TC01-0001"
    )

    headers = autenticar(usuario_org.email, "clave-1234")
    respuesta = client.post(
        "/org/receptions/confirm", json={"codigo": "CA-TC01-0001"}, headers=headers
    )

    assert respuesta.status_code == 200
    body = respuesta.json()
    assert body["estado"] == "recibido"
    assert body["codigoSeguimiento"] == "CA-TC01-0001"

    db.expire_all()
    donacion_db = db.get(Donation, donacion.id)
    need_db = db.get(Need, need.id)
    assert donacion_db.estado == DonationStatus.RECIBIDO
    assert donacion_db.confirmado_at is not None
    assert need_db.cantidad_recibida == 3


def test_tc_cu07_02_codigo_invalido_404_y_codigo_de_otro_centro_403(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """TC-CU07-02: Código inválido: 404. Código de otro centro: 403."""
    usuario_org_a, _org_a, centro_a = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc02a"
    )
    _insumo_a = _crear_insumo(db, nombre="Agua TC02A")
    # Caso A: código inexistente
    headers_a = autenticar(usuario_org_a.email, "clave-1234")
    resp_invalido = client.post(
        "/org/receptions/confirm", json={"codigo": "CA-00000000"}, headers=headers_a
    )
    assert resp_invalido.status_code == 404

    # Caso B: código válido pero pertenece al centro de otra organización
    _usuario_org_b, _org_b, centro_b = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc02b"
    )
    donante = crear_usuario("donante-tc02@test.cl", password="clave-1234", role=UserRole.DONOR)
    insumo_b = _crear_insumo(db, nombre="Agua TC02B")
    need_b = _crear_need(db, centro_b.id, insumo_b.id, requerida=10, comprometida=2, recibida=0)
    donacion_b = _crear_donacion_pendiente(
        db, donante.id, need_b, cantidad=2, codigo="CA-TC02B-0001"
    )

    resp_otro_centro = client.post(
        "/org/receptions/confirm", json={"codigo": "CA-TC02B-0001"}, headers=headers_a
    )
    assert resp_otro_centro.status_code == 403

    # Ninguno de los dos casos modifica donación ni necesidad
    db.expire_all()
    donacion_b_db = db.get(Donation, donacion_b.id)
    need_b_db = db.get(Need, need_b.id)
    assert donacion_b_db.estado == DonationStatus.PENDIENTE
    assert donacion_b_db.confirmado_at is None
    assert need_b_db.cantidad_recibida == 0


def test_tc_cu07_03_segunda_confirmacion_409_y_no_se_suma_dos_veces(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """TC-CU07-03: Segunda confirmación: 409 y no se suma dos veces."""
    usuario_org, _org, centro = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc03"
    )
    donante = crear_usuario("donante-tc03@test.cl", password="clave-1234", role=UserRole.DONOR)
    insumo = _crear_insumo(db, nombre="Agua TC03")
    need = _crear_need(db, centro.id, insumo.id, requerida=10, comprometida=3, recibida=0)
    _crear_donacion_pendiente(db, donante.id, need, cantidad=3, codigo="CA-TC03-0001")

    headers = autenticar(usuario_org.email, "clave-1234")
    primera = client.post(
        "/org/receptions/confirm", json={"codigo": "CA-TC03-0001"}, headers=headers
    )
    assert primera.status_code == 200

    segunda = client.post(
        "/org/receptions/confirm", json={"codigo": "CA-TC03-0001"}, headers=headers
    )
    assert segunda.status_code == 409

    db.expire_all()
    need_db = db.get(Need, need.id)
    assert need_db.cantidad_recibida == 3


def test_tc_cu07_extra_no_confirmar_donacion_cancelada(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """Caso faltante : una donación cancelada no debe poder confirmarse."""
    usuario_org, _org, centro = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc07cancel"
    )
    donante = crear_usuario("donante-cancel@test.cl", password="clave-1234", role=UserRole.DONOR)
    insumo = _crear_insumo(db, nombre="Agua cancelada")
    need = _crear_need(db, centro.id, insumo.id, requerida=10, comprometida=0, recibida=0)

    donacion = Donation(
        donor_id=donante.id,
        codigo_seguimiento="CA-CANCEL-0001",
        estado=DonationStatus.CANCELADA,
    )
    db.add(donacion)
    db.commit()

    item = DonationItem(
        donation_id=donacion.id,
        need_id=need.id,
        cantidad=3,
        activo=False,
    )
    db.add(item)
    db.commit()

    headers = autenticar(usuario_org.email, "clave-1234")
    respuesta = client.post(
        "/org/receptions/confirm", json={"codigo": "CA-CANCEL-0001"}, headers=headers
    )

    # No debe confirmarse una donación cancelada.
    assert respuesta.status_code == 409

    db.expire_all()
    donacion_db = db.get(Donation, donacion.id)
    need_db = db.get(Need, need.id)
    assert donacion_db.estado == DonationStatus.CANCELADA
    assert donacion_db.confirmado_at is None
    assert need_db.cantidad_recibida == 0


def test_tc_cu07_listar_recepciones_pendientes(
    db, client, crear_usuario, crear_organizacion, autenticar
):
    """Cobertura CU-07: lista las donaciones pendientes del centro de la org."""
    usuario_org, _org, centro = _crear_org_con_centro(
        db, crear_usuario, crear_organizacion, "tc07pending"
    )
    donante = crear_usuario("donante-pending@test.cl", password="clave-1234", role=UserRole.DONOR)
    insumo = _crear_insumo(db, nombre="Agua pendiente")
    need = _crear_need(db, centro.id, insumo.id, requerida=10, comprometida=2, recibida=0)
    _crear_donacion_pendiente(db, donante.id, need, cantidad=2, codigo="CA-PEND-0001")

    headers = autenticar(usuario_org.email, "clave-1234")
    respuesta = client.get("/org/receptions/pending", headers=headers)

    assert respuesta.status_code == 200
    body = respuesta.json()
    assert len(body) == 1
    assert body[0]["codigoSeguimiento"] == "CA-PEND-0001"
    assert body[0]["items"][0]["insumoNombre"] == "Agua pendiente"
    assert body[0]["items"][0]["cantidad"] == 2

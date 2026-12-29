import uuid

import pytest
from sqlalchemy import select

from app.models import (
    Center,
    Donation,
    DonationItem,
    DonationStatus,
    InsumoCategory,
    MotivoCancelacion,
    Need,
    NeedStatus,
    Urgencia,
    UserRole,
)

pytestmark = pytest.mark.integracion


def test_it_11_vinculo_centro_emergencia_necesidades_y_consulta_publica_mapa(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_emergencia,
    crear_centro,
    crear_insumo,
    autenticar,
):
    """IT-11: routers/org + routers/center -> org_service <-> center_service <-> BD."""
    u_org = crear_usuario("org-it11@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(
        u_org,
        nombre="Org Biobío Ayuda",
        region="Biobío",
        contacto_nombre="Camila Soto",
        telefono="+56955556666",
    )
    centro = crear_centro(
        org,
        nombre="Centro Talcahuano",
        zona="Talcahuano",
        direccion="Colón 200",
        latitud=-36.7249,
        longitud=-73.1168,
    )
    emergencia = crear_emergencia(nombre="Incendio Biobío 2026", zona="Biobío")
    agua = crear_insumo(
        nombre="Agua purificada", categoria=InsumoCategory.AGUA, unidad="litros"
    )
    frazada = crear_insumo(
        nombre="Frazada polar", categoria=InsumoCategory.ABRIGO, unidad="unidades"
    )

    headers_org = autenticar("org-it11@prueba.cl")

    # 1) Vincular centro a emergencia activa (CU-20)
    resp_vincular = client.put(
        "/org/center",
        headers=headers_org,
        json={
            "nombre": "Centro Talcahuano",
            "direccion": "Colón 200",
            "zona": "Talcahuano",
            "horarioAtencion": "09:00-19:00",
            "latitud": -36.7249,
            "longitud": -73.1168,
            "emergencyId": str(emergencia.id),
        },
    )
    assert resp_vincular.status_code == 200, resp_vincular.text
    assert resp_vincular.json()["emergencia"]["id"] == str(emergencia.id)

    db.expire_all()
    assert db.get(Center, centro.id).emergency_id == emergencia.id

    # 2) Publicar y editar necesidades (CU-03)
    resp_agua = client.post(
        "/org/needs",
        headers=headers_org,
        json={"insumoId": str(agua.id), "cantidadRequerida": 20, "urgencia": "alta"},
    )
    assert resp_agua.status_code == 201, resp_agua.text

    resp_frazada = client.post(
        "/org/needs",
        headers=headers_org,
        json={"insumoId": str(frazada.id), "cantidadRequerida": 10, "urgencia": "baja"},
    )
    assert resp_frazada.status_code == 201, resp_frazada.text
    frazada_need_id = resp_frazada.json()["id"]

    resp_edit = client.put(
        f"/org/needs/{frazada_need_id}",
        headers=headers_org,
        json={"cantidadRequerida": 15, "urgencia": "media"},
    )
    assert resp_edit.status_code == 200, resp_edit.text
    assert resp_edit.json()["cantidadRequerida"] == 15
    assert resp_edit.json()["urgencia"] == "media"

    # 3) Consulta pública / mapa con filtros (CU-10 / CU-11)
    resp_lista = client.get(
        "/centers",
        params={
            "region": "Biobío",
            "emergenciaId": str(emergencia.id),
            "orden": "cobertura_asc",
        },
    )
    assert resp_lista.status_code == 200
    centros_api = resp_lista.json()
    assert len(centros_api) == 1
    c_dto = centros_api[0]
    assert c_dto["id"] == str(centro.id)
    assert c_dto["emergenciaNombre"] == "Incendio Biobío 2026"
    assert c_dto["estado"] == "critico"
    assert c_dto["latitud"] == pytest.approx(-36.7249)
    # Urgentes primero: Agua (alta) antes que Frazada (media)
    assert c_dto["necesidadesUrgentes"] == ["Agua purificada", "Frazada polar"]

    # 4) Detalle y necesidades activas del centro (CU-04)
    resp_detalle = client.get(f"/centers/{centro.id}")
    assert resp_detalle.status_code == 200
    assert resp_detalle.json()["coordinador"] == "Camila Soto"
    assert len(resp_detalle.json()["necesidades"]) == 2

    resp_activas = client.get(f"/centers/{centro.id}/needs")
    assert resp_activas.status_code == 200
    assert len(resp_activas.json()) == 2

    # 5) Cierre manual de necesidad la excluye de /centers/{id}/needs
    resp_cerrar = client.patch(
        f"/org/needs/{frazada_need_id}/cerrar", headers=headers_org
    )
    assert resp_cerrar.status_code == 200
    assert resp_cerrar.json()["estado"] == "cerrada"

    resp_activas_post = client.get(f"/centers/{centro.id}/needs")
    assert resp_activas_post.status_code == 200
    assert [n["insumo"]["nombre"] for n in resp_activas_post.json()] == [
        "Agua purificada"
    ]

    db.expire_all()
    assert db.get(Need, uuid.UUID(frazada_need_id)).estado == NeedStatus.CERRADA


def test_it_12_errores_necesidades_cascada_cierre_y_centro_inexistente(
    client,
    db,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    autenticar,
):
    """IT-12: errores 409/422/404 y efecto lateral de cierre manual sobre donación pendiente."""
    u_org = crear_usuario("org-it12@prueba.cl", role=UserRole.ORG)
    u_donor = crear_usuario("donor-it12@prueba.cl", role=UserRole.DONOR)
    org = crear_organizacion(u_org, nombre="Org Cascada")
    centro = crear_centro(org, nombre="Centro Cascada")
    insumo = crear_insumo(nombre="Alcohol gel", categoria=InsumoCategory.HIGIENE, unidad="frascos")
    need = crear_necesidad(centro, insumo, cantidad_requerida=10, urgencia=Urgencia.ALTA)

    headers_org = autenticar("org-it12@prueba.cl")
    headers_donor = autenticar("donor-it12@prueba.cl")

    # Donante compromete 4 unidades (deja donación pendiente)
    resp_don = client.post(
        "/donations",
        headers=headers_donor,
        json={"items": [{"needId": str(need.id), "cantidad": 4}]},
    )
    assert resp_don.status_code == 201
    donation_id = uuid.UUID(resp_don.json()["id"])

    # 1) Duplicar necesidad activa para mismo insumo -> 409
    resp_dup = client.post(
        "/org/needs",
        headers=headers_org,
        json={"insumoId": str(insumo.id), "cantidadRequerida": 5, "urgencia": "media"},
    )
    assert resp_dup.status_code == 409

    # 2) Bajar meta por debajo de lo comprometido (4) -> 422
    resp_meta_baja = client.put(
        f"/org/needs/{need.id}",
        headers=headers_org,
        json={"cantidadRequerida": 2, "urgencia": "alta"},
    )
    assert resp_meta_baja.status_code == 422

    # 3) Cerrar necesidad activa -> cancela en cascada el ítem y donación pendiente
    resp_close = client.patch(f"/org/needs/{need.id}/cerrar", headers=headers_org)
    assert resp_close.status_code == 200
    assert resp_close.json()["estado"] == "cerrada"

    db.expire_all()
    need_db = db.get(Need, need.id)
    don_db = db.get(Donation, donation_id)
    item_db = db.scalar(select(DonationItem).where(DonationItem.donation_id == donation_id))
    assert need_db.estado == NeedStatus.CERRADA
    assert need_db.cantidad_comprometida == 0
    assert don_db.estado == DonationStatus.CANCELADA
    assert item_db.activo is False
    assert item_db.motivo_cancelacion == MotivoCancelacion.CIERRE_NECESIDAD

    # 4) Editar o volver a cerrar necesidad cerrada -> 409
    assert (
        client.put(
            f"/org/needs/{need.id}",
            headers=headers_org,
            json={"cantidadRequerida": 10, "urgencia": "baja"},
        ).status_code
        == 409
    )
    assert client.patch(f"/org/needs/{need.id}/cerrar", headers=headers_org).status_code == 409

    # 5) Centro inexistente en consulta pública -> 404
    fake_id = uuid.uuid4()
    assert client.get(f"/centers/{fake_id}").status_code == 404
    assert client.get(f"/centers/{fake_id}/needs").status_code == 404

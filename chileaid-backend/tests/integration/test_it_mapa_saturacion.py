import pytest

from app.models import UserRole

pytestmark = pytest.mark.integracion


def test_it_22_saturacion_del_mapa_sigue_a_los_aportes_y_centros_sin_coordenadas(
    client,
    crear_usuario,
    crear_organizacion,
    crear_centro,
    crear_insumo,
    crear_necesidad,
    crear_emergencia,
    autenticar,
):
    """IT-22: routers/donation + routers/center -> donation_service <-> center_service <-> BD."""
    emergencia = crear_emergencia(nombre="Incendio Ñuble 2026")
    org = crear_organizacion(
        crear_usuario("org-it22@prueba.cl", role=UserRole.ORG),
        nombre="Org Mapa",
        region="Biobío",
    )
    otra = crear_organizacion(
        crear_usuario("otra-it22@prueba.cl", role=UserRole.ORG),
        nombre="Org Maule",
        region="Maule",
    )
    agua = crear_insumo()
    centro_a = crear_centro(
        org, nombre="Centro A", latitud=-36.82, longitud=-73.05, emergency_id=emergencia.id
    )
    centro_b = crear_centro(
        org, nombre="Centro B", latitud=-36.60, longitud=-72.10, emergency_id=emergencia.id
    )
    centro_c = crear_centro(
        org, nombre="Centro C", latitud=-37.00, longitud=-72.90, emergency_id=emergencia.id
    )
    sin_coordenadas = crear_centro(org, nombre="Centro sin coordenadas")
    crear_centro(otra, nombre="Centro Talca", latitud=-35.42, longitud=-71.65)
    crear_necesidad(centro_a, agua, cantidad_requerida=100)
    necesidad_b = crear_necesidad(centro_b, agua, cantidad_requerida=100)
    necesidad_c = crear_necesidad(centro_c, agua, cantidad_requerida=40)

    crear_usuario("donor-it22@prueba.cl", role=UserRole.DONOR)
    headers_donor = autenticar("donor-it22@prueba.cl")
    for necesidad, cantidad in ((necesidad_b, 1), (necesidad_c, 40)):
        resp = client.post(
            "/donations",
            headers=headers_donor,
            json={"items": [{"needId": str(necesidad.id), "cantidad": cantidad}]},
        )
        assert resp.status_code == 201, resp.text

    resp_mapa = client.get(
        "/centers", params={"region": "Biobío", "emergenciaId": str(emergencia.id)}
    )
    assert resp_mapa.status_code == 200
    por_nombre = {c["nombre"]: c for c in resp_mapa.json()}
    assert set(por_nombre) == {"Centro A", "Centro B", "Centro C"}
    assert (por_nombre["Centro A"]["cobertura"], por_nombre["Centro A"]["estado"]) == (0, "critico")
    assert (por_nombre["Centro B"]["cobertura"], por_nombre["Centro B"]["estado"]) == (1, "en_capacidad")
    assert (por_nombre["Centro C"]["cobertura"], por_nombre["Centro C"]["estado"]) == (100, "cerrado")
    assert por_nombre["Centro C"]["necesidadesUrgentes"] == []

    criticos = client.get("/centers", params={"estado": "critico"}).json()
    assert [c["nombre"] for c in criticos] == ["Centro A", "Centro sin coordenadas", "Centro Talca"]

    ordenados = client.get(
        "/centers", params={"region": "Biobío", "orden": "cobertura_asc"}
    ).json()
    assert [c["cobertura"] for c in ordenados] == sorted(c["cobertura"] for c in ordenados)

    listado = {c["id"]: c for c in client.get("/centers", params={"region": "Biobío"}).json()}
    assert listado[str(sin_coordenadas.id)]["latitud"] is None
    assert listado[str(sin_coordenadas.id)]["longitud"] is None
    assert client.get(f"/centers/{sin_coordenadas.id}").status_code == 200

    assert client.get("/centers", params={"region": "Atacama"}).json() == []

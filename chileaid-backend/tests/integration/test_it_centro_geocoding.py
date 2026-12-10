import httpx
import pytest
from sqlalchemy import select

from app.models import Center, CenterStatus, EmergencyStatus, UserRole

pytestmark = pytest.mark.integracion


class _FakeResponse:
    def __init__(self, status_code: int, payload):
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=httpx.Request("GET", "https://nominatim.stub/search"),
                response=httpx.Response(self.status_code),
            )

    def json(self):
        return self._payload


def test_it_1_alta_centro_sin_coordenadas_geocodifica_y_persiste(
    client, db, crear_usuario, crear_organizacion, crear_emergencia, autenticar, monkeypatch
):
    """IT-1: routers/org -> org_service <-> geocoding_service (httpx) <-> BD centers."""
    usuario = crear_usuario("org-geo@prueba.cl", role=UserRole.ORG)
    org = crear_organizacion(usuario, nombre="Fundación Biobío")
    emergencia = crear_emergencia(nombre="Incendio Concepción", estado=EmergencyStatus.ACTIVA)

    llamadas = []

    def fake_get(url, params=None, headers=None, timeout=None):
        llamadas.append({"url": url, "params": params, "headers": headers, "timeout": timeout})
        return _FakeResponse(
            200,
            [
                {
                    "lat": "-36.82699",
                    "lon": "-73.04977",
                    "display_name": "Concepción, Biobío, Chile",
                }
            ],
        )

    monkeypatch.setattr("app.services.geocoding_service.httpx.get", fake_get)
    headers = autenticar("org-geo@prueba.cl")

    respuesta = client.post(
        "/org/center",
        headers=headers,
        json={
            "nombre": "Centro Concepción",
            "direccion": "O'Higgins 550",
            "zona": "Biobío",
            "horarioAtencion": "09:00-18:00",
            "emergencyId": str(emergencia.id),
        },
    )

    assert respuesta.status_code == 201, respuesta.text
    body = respuesta.json()
    assert body["latitud"] == pytest.approx(-36.82699)
    assert body["longitud"] == pytest.approx(-73.04977)
    assert body["emergencia"]["id"] == str(emergencia.id)

    # Efecto lateral: llamada al cliente externo Nominatim con sesgo a Chile
    assert len(llamadas) == 1
    assert llamadas[0]["params"]["countrycodes"] == "cl"
    assert llamadas[0]["params"]["q"] == "O'Higgins 550, Biobío, Chile"

    # Estado en BD: fila persistida en centers con coordenadas y vínculo
    center_db = db.scalar(select(Center).where(Center.organization_id == org.id))
    assert center_db is not None
    assert float(center_db.latitud) == pytest.approx(-36.82699)
    assert float(center_db.longitud) == pytest.approx(-73.04977)
    assert center_db.emergency_id == emergencia.id
    assert center_db.estado == CenterStatus.ACTIVO


def test_it_2_degradacion_elegante_timeout_nominatim_y_rechazo_emergencia_cerrada(
    client, db, crear_usuario, crear_organizacion, crear_emergencia, autenticar, monkeypatch
):
    """IT-2: timeout en Nominatim no bloquea el alta; emergencia cerrada devuelve 422."""
    # Escenario A: timeout de Nominatim -> alta degradada sin coordenadas
    u1 = crear_usuario("org-timeout@prueba.cl", role=UserRole.ORG)
    org1 = crear_organizacion(u1, nombre="Org Timeout")

    def fake_timeout(*args, **kwargs):
        raise httpx.TimeoutException("Nominatim no respondió a tiempo")

    monkeypatch.setattr("app.services.geocoding_service.httpx.get", fake_timeout)
    headers1 = autenticar("org-timeout@prueba.cl")

    resp_alta = client.post(
        "/org/center",
        headers=headers1,
        json={
            "nombre": "Centro Talcahuano",
            "direccion": "Colón 100",
            "zona": "Biobío",
        },
    )
    assert resp_alta.status_code == 201, resp_alta.text
    assert resp_alta.json()["latitud"] is None
    assert resp_alta.json()["longitud"] is None

    resp_geo = client.get("/geocode", params={"q": "Colón 100, Biobío"}, headers=headers1)
    assert resp_geo.status_code == 200
    assert resp_geo.json() is None

    center1_db = db.scalar(select(Center).where(Center.organization_id == org1.id))
    assert center1_db is not None
    assert center1_db.latitud is None
    assert center1_db.longitud is None

    # Escenario B: emergencia cerrada -> 422 y sin fila creada en BD
    u2 = crear_usuario("org-cerrada@prueba.cl", role=UserRole.ORG)
    org2 = crear_organizacion(u2, nombre="Org Cerrada")
    emergencia_cerrada = crear_emergencia(
        nombre="Emergencia Antigua", estado=EmergencyStatus.CERRADA
    )
    headers2 = autenticar("org-cerrada@prueba.cl")

    resp_err = client.post(
        "/org/center",
        headers=headers2,
        json={
            "nombre": "Centro Rechazado",
            "direccion": "Aníbal Pinto 200",
            "zona": "Biobío",
            "emergencyId": str(emergencia_cerrada.id),
        },
    )
    assert resp_err.status_code == 422
    assert "cerrada" in resp_err.json()["detail"].lower()

    center2_db = db.scalar(select(Center).where(Center.organization_id == org2.id))
    assert center2_db is None

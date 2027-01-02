import uuid

import httpx
import pytest

from app.routers.geocode import geocode_address
from app.services import geocoding_service
from app.services.geocoding_service import GeocodeHit, geocode

pytestmark = pytest.mark.unit


class RespuestaFalsa:
    def __init__(self, datos=None, status_code=200, json_error=None):
        self.datos = datos
        self.status_code = status_code
        self.json_error = json_error

    def raise_for_status(self):
        if self.status_code >= 400:
            peticion = httpx.Request("GET", "https://nominatim.test/search")
            raise httpx.HTTPStatusError(
                "error", request=peticion, response=httpx.Response(self.status_code, request=peticion)
            )

    def json(self):
        if self.json_error:
            raise self.json_error
        return self.datos


@pytest.fixture
def nominatim(monkeypatch):
    llamadas = []

    def configurar(respuesta=None, error=None):
        def falso_get(url, **kwargs):
            llamadas.append((url, kwargs))
            if error:
                raise error
            return respuesta

        monkeypatch.setattr(geocoding_service.httpx, "get", falso_get)
        return llamadas

    return configurar


def test_geocode_devuelve_el_primer_resultado(nominatim):
    llamadas = nominatim(
        RespuestaFalsa(
            [
                {"lat": "-36.8270", "lon": "-73.0503", "display_name": "Concepción, Biobío"},
                {"lat": "0", "lon": "0", "display_name": "otro"},
            ]
        )
    )

    hit = geocode("  Barros Arana 500, Concepción ")

    assert hit == GeocodeHit(latitud=-36.827, longitud=-73.0503, display_name="Concepción, Biobío")
    url, kwargs = llamadas[0]
    assert url.endswith("/search")
    assert kwargs["params"]["q"] == "Barros Arana 500, Concepción"
    assert kwargs["params"]["countrycodes"] == "cl"
    assert "User-Agent" in kwargs["headers"]


def test_geocode_sin_display_name_usa_texto_vacio(nominatim):
    nominatim(RespuestaFalsa([{"lat": "-33.45", "lon": "-70.66"}]))

    assert geocode("Santiago").display_name == ""


def test_geocode_con_consulta_vacia_no_llama_al_servicio(nominatim):
    llamadas = nominatim(RespuestaFalsa([]))

    assert geocode("   ") is None
    assert llamadas == []


@pytest.mark.parametrize(
    "configuracion",
    [
        {"respuesta": RespuestaFalsa([])},
        {"respuesta": RespuestaFalsa(status_code=503)},
        {"respuesta": RespuestaFalsa(json_error=ValueError("no es JSON"))},
        {"error": httpx.TimeoutException("sin respuesta")},
        {"error": httpx.ConnectError("sin red")},
        {"respuesta": RespuestaFalsa([{"lat": "-33.45"}])},
        {"respuesta": RespuestaFalsa([{"lat": "norte", "lon": "-70.66"}])},
        {"respuesta": RespuestaFalsa([None])},
    ],
    ids=[
        "sin-resultados",
        "error-http",
        "json-invalido",
        "timeout",
        "sin-red",
        "falta-lon",
        "lat-no-numerica",
        "resultado-nulo",
    ],
)
def test_geocode_devuelve_none_ante_cualquier_fallo(nominatim, configuracion):
    nominatim(**configuracion)

    assert geocode("Colón 100, Talcahuano") is None


def test_router_geocode_convierte_el_resultado(monkeypatch):
    monkeypatch.setattr(
        geocoding_service,
        "geocode",
        lambda q: GeocodeHit(latitud=-36.72, longitud=-73.11, display_name=f"{q}, Chile"),
    )

    resultado = geocode_address(q="Colón 100", _org_id=uuid.uuid4())

    assert resultado.latitud == -36.72
    assert resultado.longitud == -73.11
    assert resultado.display_name == "Colón 100, Chile"


def test_router_geocode_sin_resultado_devuelve_none(monkeypatch):
    monkeypatch.setattr(geocoding_service, "geocode", lambda q: None)

    assert geocode_address(q="Dirección inventada", _org_id=uuid.uuid4()) is None

from app.models import UserRole
from app.services import geocoding_service


class RespuestaNominatim:
    def __init__(self, resultados):
        self.resultados = resultados

    def raise_for_status(self):
        pass

    def json(self):
        return self.resultados


def simular_nominatim(monkeypatch, resultados):
    consultas = []

    def falso_get(url, params, **kwargs):
        consultas.append(params["q"])
        return RespuestaNominatim(resultados)

    monkeypatch.setattr(geocoding_service.httpx, "get", falso_get)
    return consultas


def organizacion_sin_centro(crear_usuario, crear_organizacion, autenticar, region):
    email = "org-mapa@prueba.cl"
    organizacion = crear_organizacion(
        crear_usuario(email, role=UserRole.ORG), nombre="Fundación Mapa", region=region
    )
    return {"organizacion": organizacion, "headers": autenticar(email)}


def crear_centro_sin_coordenadas(client, headers, direccion, zona):
    respuesta = client.post(
        "/org/center",
        headers=headers,
        json={"nombre": "Centro por dirección", "direccion": direccion, "zona": zona},
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()

import pytest

from app.models import UserRole

pytestmark = pytest.mark.integracion


def test_usuario_creado_puede_autenticarse(client, crear_usuario, autenticar):
    crear_usuario("donante@prueba.cl", role=UserRole.DONOR)

    respuesta = client.get("/auth/me", headers=autenticar("donante@prueba.cl"))

    assert respuesta.status_code == 200
    assert respuesta.json()["role"] == "donor"

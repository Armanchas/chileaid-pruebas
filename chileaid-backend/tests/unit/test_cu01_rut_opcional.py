import pytest

from app.schemas.auth import OrgRegisterRequest

pytestmark = pytest.mark.unit


@pytest.fixture
def datos_registro():
    return {
        "nombre": "Fundación Manos Unidas",
        "tipoCentro": "centro_acopio",
        "direccion": "Av. Siempre Viva 742",
        "contactoNombre": "Laura Méndez",
        "email": "nueva.org@chileaid.cl",
        "telefono": "+56987654321",
        "region": "Biobío",
        "password": "secreta123",
        "confirmPassword": "secreta123",
    }


@pytest.mark.parametrize("rut", ["", "   ", "\t"], ids=["vacio", "espacios", "tabulacion"])
def test_rut_en_blanco_se_trata_como_omitido(datos_registro, rut):
    registro = OrgRegisterRequest(**datos_registro, rut=rut)

    assert registro.rut is None


def test_rut_omitido_es_nulo(datos_registro):
    assert OrgRegisterRequest(**datos_registro).rut is None


def test_rut_nulo_se_acepta(datos_registro):
    assert OrgRegisterRequest(**datos_registro, rut=None).rut is None


def test_rut_informado_se_conserva(datos_registro):
    registro = OrgRegisterRequest(**datos_registro, rut="76.543.210-9")

    assert registro.rut == "76.543.210-9"

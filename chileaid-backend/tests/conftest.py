import os
import tempfile
from datetime import date
from pathlib import Path

_DB = Path(tempfile.mkdtemp(prefix="chileaid-tests-")) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_DB}"
os.environ.setdefault("SECRET_KEY", "clave-solo-para-pruebas-0123456789abcdef")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.limiter import limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Base,
    Center,
    CenterStatus,
    Emergency,
    EmergencyStatus,
    EmergencyType,
    Insumo,
    InsumoCategory,
    Need,
    NeedStatus,
    Organization,
    OrganizationStatus,
    TipoCentro,
    Urgencia,
    User,
    UserRole,
)
from app.services import storage_service  # noqa: E402


@pytest.fixture(autouse=True)
def base_limpia():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.enabled = False
    storage_service._s3_client = None
    yield
    storage_service._s3_client = None


@pytest.fixture
def db():
    with SessionLocal() as sesion:
        yield sesion


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def crear_usuario(db):
    def _crear(email, password="clave-1234", role=UserRole.DONOR, **datos):
        usuario = User(
            email=email, password_hash=hash_password(password), role=role, **datos
        )
        db.add(usuario)
        db.commit()
        return usuario

    return _crear


@pytest.fixture
def crear_organizacion(db):
    def _crear(
        usuario,
        nombre="Organización de prueba",
        tipo_centro=TipoCentro.CENTRO_ACOPIO,
        estado=OrganizationStatus.ACTIVA,
        **datos,
    ):
        organizacion = Organization(
            user_id=usuario.id,
            nombre=nombre,
            tipo_centro=tipo_centro,
            estado=estado,
            **datos,
        )
        db.add(organizacion)
        db.commit()
        db.refresh(organizacion)
        return organizacion

    return _crear


@pytest.fixture
def crear_emergencia(db):
    def _crear(
        nombre="Emergencia Biobío",
        tipo=EmergencyType.INCENDIO,
        zona="Biobío",
        fecha_inicio=date(2026, 10, 1),
        estado=EmergencyStatus.ACTIVA,
        **datos,
    ):
        emergencia = Emergency(
            nombre=nombre,
            tipo=tipo,
            zona=zona,
            fecha_inicio=fecha_inicio,
            estado=estado,
            **datos,
        )
        db.add(emergencia)
        db.commit()
        db.refresh(emergencia)
        return emergencia

    return _crear


@pytest.fixture
def crear_centro(db):
    def _crear(
        organizacion,
        nombre="Centro de prueba",
        zona="Biobío",
        direccion="Av. O'Higgins 100",
        estado=CenterStatus.ACTIVO,
        **datos,
    ):
        centro = Center(
            organization_id=organizacion.id,
            nombre=nombre,
            zona=zona,
            direccion=direccion,
            estado=estado,
            **datos,
        )
        db.add(centro)
        db.commit()
        db.refresh(centro)
        return centro

    return _crear


@pytest.fixture
def crear_insumo(db):
    def _crear(
        nombre="Agua embotellada",
        categoria=InsumoCategory.AGUA,
        unidad="litros",
        **datos,
    ):
        insumo = Insumo(
            nombre=nombre,
            categoria=categoria,
            unidad=unidad,
            **datos,
        )
        db.add(insumo)
        db.commit()
        db.refresh(insumo)
        return insumo

    return _crear


@pytest.fixture
def crear_necesidad(db):
    def _crear(
        centro,
        insumo,
        cantidad_requerida=10,
        urgencia=Urgencia.ALTA,
        estado=NeedStatus.ACTIVA,
        **datos,
    ):
        necesidad = Need(
            center_id=centro.id,
            insumo_id=insumo.id,
            cantidad_requerida=cantidad_requerida,
            urgencia=urgencia,
            estado=estado,
            **datos,
        )
        db.add(necesidad)
        db.commit()
        db.refresh(necesidad)
        return necesidad

    return _crear


@pytest.fixture
def autenticar(client):
    def _autenticar(email, password="clave-1234"):
        respuesta = client.post("/auth/login", json={"email": email, "password": password})
        assert respuesta.status_code == 200, respuesta.text
        return {"Authorization": f"Bearer {respuesta.json()['access_token']}"}

    return _autenticar

import os
import tempfile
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
from app.models import Base, Organization, TipoCentro, User, UserRole  # noqa: E402


@pytest.fixture(autouse=True)
def base_limpia():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.enabled = False
    yield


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
    def _crear(usuario, nombre="Organización de prueba", **datos):
        organizacion = Organization(
            user_id=usuario.id,
            nombre=nombre,
            tipo_centro=TipoCentro.CENTRO_ACOPIO,
            **datos,
        )
        db.add(organizacion)
        db.commit()
        return organizacion

    return _crear


@pytest.fixture
def autenticar(client):
    def _autenticar(email, password="clave-1234"):
        respuesta = client.post("/auth/login", json={"email": email, "password": password})
        assert respuesta.status_code == 200, respuesta.text
        return {"Authorization": f"Bearer {respuesta.json()['access_token']}"}

    return _autenticar

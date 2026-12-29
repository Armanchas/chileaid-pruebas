# Pruebas del backend

Pruebas unitarias, de integración y escenarios BDD (Gherkin en español con
`pytest-bdd`). Usan SQLite en un archivo temporal: no necesitan Docker ni
PostgreSQL.

## Ejecutar

Desde `chileaid-backend/`:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest                                   # todas las pruebas
pytest -m unit                           # solo unitarias
pytest -m integracion                    # solo integración
pytest --cov --cov-report=term-missing   # con cobertura
pytest --cov --cov-report=xml            # genera coverage.xml (SonarQube)
```

## Estructura

| Carpeta | Contenido |
|---|---|
| `unit/` | Pruebas unitarias de servicios y utilidades |
| `integration/` | Flujos entre componentes, vía la API y la base de datos |
| `features/` | Escenarios Gherkin (`.feature`, con `# language: es`) |
| `steps/` | Glue de los escenarios (`test_<nombre>.py`) |
| `conftest.py` | Base de datos limpia por prueba y fixtures compartidos |

## Fixtures compartidos

| Fixture | Para qué |
|---|---|
| `client` | Cliente HTTP contra la app (`TestClient`) |
| `db` | Sesión de base de datos |
| `crear_usuario(email, password, role, **datos)` | Inserta un usuario con contraseña hasheada |
| `autenticar(email, password)` | Inicia sesión y devuelve el header `Authorization` |

Cada prueba parte con las tablas vacías y con el límite de intentos de login
desactivado.

## Cobertura

`.coveragerc` mide los routers, services, dependencies y `core/security.py`,
es decir, los módulos de los 20 casos de uso. Modelos, esquemas, configuración
y conexión a la base quedan fuera porque solo declaran datos. Si se agrega un
módulo nuevo, sumarlo en `[report] include`.

Para medir solo con pruebas unitarias:

```bash
pytest -m unit --ignore=tests/unit/test_cu03_router_necesidades.py --cov --cov-report=term-missing
```

## Ejecución automática

`.github/workflows/pruebas.yml` corre estos mismos comandos en cada Pull Request
hacia `develop` o `main`, y en cada push a `develop`: primero las unitarias con
cobertura y después la suite completa (unitarias, API, integración y BDD). Deja
el `coverage.xml` como artefacto de la ejecución.

## Gherkin en español

La primera línea de cada `.feature` debe ser `# language: es`. Palabras clave
(según la [documentación de Gherkin](https://cucumber.io/docs/gherkin/languages)):

| Inglés | Español |
|---|---|
| Feature | `Característica` |
| Background | `Antecedentes` |
| Scenario | `Escenario` (o `Ejemplo`) |
| Scenario Outline | `Esquema del escenario` |
| Examples | `Ejemplos` |
| Given / When / Then | `Dado` / `Cuando` / `Entonces` |
| And / But | `Y` / `Pero` |

`Característica`, `Escenario`, `Antecedentes` y `Ejemplos` llevan dos puntos;
`Dado`, `Cuando`, `Entonces`, `Y` y `Pero` no.

## Cómo organizar las pruebas de un caso de uso

Un archivo por caso de uso, con los tres escenarios de `documentación/TC.md`
(exitoso, negativo y límite). El nombre del escenario empieza con el código del
caso de prueba.

```gherkin
# language: es
Característica: Comprometer aporte
  Escenario: TC-CU05-01 Aporte válido queda pendiente
    Dado un donante con sesión iniciada
    Y una necesidad activa con cupo disponible
    Cuando compromete una cantidad menor al cupo
    Entonces el aporte queda en estado "pendiente"
```

| Archivo | Nombre |
|---|---|
| Escenarios | `features/cu05_comprometer_aporte.feature` |
| Glue | `steps/test_cu05_comprometer_aporte.py` |
| Unitarias | `unit/test_donation_service.py` |
| Integración | `integration/test_flujo_<nombre>.py` |

Reglas de los escenarios: describen comportamiento del negocio, no detalles
técnicos (nada de endpoints ni SQL en el texto); un escenario prueba una sola
cosa; los datos de apoyo se crean en `Dado` con los fixtures compartidos.

## Convención de pruebas

- Unitarias: `tests/unit/test_<modulo>.py`, con `pytestmark = pytest.mark.unit`.
- Integración: `tests/integration/test_<flujo>.py`, con `pytestmark = pytest.mark.integracion`.
- BDD: `tests/features/<caso>.feature` y `tests/steps/test_<caso>.py`.

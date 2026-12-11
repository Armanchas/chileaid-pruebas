# Pruebas de Integración — ChileAid

Documento de diseño, estrategia y evidencia de las pruebas de integración a nivel de servicio y módulo del backend de **ChileAid** (asignatura *ICC735 - Pruebas de software*, actividad *08 - Pruebas de integración*).

> **Alcance**: Todas las pruebas operan sin interfaz gráfica ni webdrivers; las entradas se realizan directamente contra los controladores REST de FastAPI (`TestClient`) y los servicios de aplicación, verificando colaboración entre módulos, persistencia en base de datos y efectos laterales.

---

## 1. Estrategia de Integración

### Enfoque elegido: Integración Incremental Híbrida (Sandwich)

De acuerdo con la arquitectura en capas del backend (`routers → schemas → services → models`) y el patrón de clientes externos desacoplados, se adopta una estrategia **Híbrida (Sandwich)**:

1. **Capa inferior (Bottom-Up — Núcleo de dominio y persistencia)**:
   Se integran primero los modelos ORM de SQLAlchemy (`User`, `Organization`, `Center`, `Emergency`, `Insumo`, `Need`, `Donation`, `DonationItem`, `DistributionLot`, `ActivityLog`) con los servicios núcleo (`org_service`, `admin_service`, `donation_service`, `reception_service`, `distribution_service`, `activity_service`) sobre una base SQLite limpia por prueba, asegurando que las restricciones relacionales (`CheckConstraint` de no-sobrestock, claves foráneas, transacciones atómicas y valores derivados) operen correctamente antes de exponer flujos completos.
2. **Capa superior (Top-Down — Controladores REST y seguridad)**:
   Las peticiones ingresan por los routers de FastAPI (`/org/*`, `/admin/*`, `/donations/*`, `/geocode`) a través de `TestClient`, validando contratos Pydantic (`schemas/`), autenticación JWT y autorización por rol (`require_role`, `get_current_organization_id`), hasta converger en los servicios de aplicación y la base de datos.
3. **Fronteras externas (Stubs controlados)**:
   Los clientes externos no deterministas o dependientes de red se sustituyen mediante *stubs* en memoria (`monkeypatch`) para hacer las pruebas reproducibles y poder provocar fallos/timeouts de forma determinista:
   - **Nominatim / OpenStreetMap** (`httpx.get` en `geocoding_service`): stub de respuesta exitosa, respuesta vacía y fallo por `httpx.TimeoutException` / error HTTP.
   - **Almacenamiento S3** (`boto3.client` en `storage_service`): stub para `generate_presigned_post`, `generate_presigned_url`, simulación de `ClientError` y ausencia de variables `S3_*`.

### Qué se ejecuta real vs. stub

| Componente | Modo en pruebas | Justificación |
|---|---|---|
| Routers FastAPI + Pydantic + JWT/RBAC | **Real** | Valida contratos HTTP/JSON, códigos de estado y aislamiento por rol/`organization_id` |
| Servicios de aplicación (`app/services/*`) | **Real** | Valida la colaboración real entre servicios (ej. `admin_service ↔ activity_service`) |
| SQLAlchemy ORM + BD SQLite temporal | **Real** | Verifica persistencia real, integridad referencial y rollback en errores |
| Nominatim (`httpx`) y S3 (`boto3`) | **Stub** | Evita dependencia de red/credenciales y permite simular timeouts y errores `503` |

*(Nota técnica: en SQLite `SELECT ... FOR UPDATE` no bloquea filas como en PostgreSQL; la coherencia de concurrencia en pruebas locales queda cubierta por el bloqueo optimista `Need.version_id` y la restricción `ck_need_no_sobrestock`.)*

### Orden de integración

1. **Integración 1**: Alta/geocodificación de centro (`routers/org.py` → `org_service` ↔ `geocoding_service` ↔ `Center`).
2. **Integración 2**: Respaldo documental de organizaciones (`routers/org.py` → `document_service` ↔ `storage_service` ↔ `OrganizationDocument`).
3. **Integración 3**: Moderación administrativa y auditoría (`routers/admin.py` → `admin_service` ↔ `activity_service` ↔ `Organization` + `ActivityLog`).
4. **Integración 4**: Ciclo completo de aporte, recepción y stock (`routers/donation.py` + `routers/org.py` → `donation_service` ↔ `reception_service` ↔ `distribution_service` ↔ `Need` + `Donation` + `DistributionLot`).

---

## 2. Diseño de Casos de Prueba de Integración

### Integración 1: Alta de centro operativo y geocodificación (`org_service` ↔ `geocoding_service` ↔ BD `centers`)

#### `IT-1` – Alta de centro sin coordenadas geocodifica vía Nominatim y persiste ubicación
- **Integración**: `routers/org.py` → `org_service.create_center_for_organization` ↔ `geocoding_service.geocode` (`httpx`) ↔ BD (`centers`)
- **Precondiciones/Fixture**:
  - Usuario con rol `org` autenticado y su `Organization` creada en BD (sin `Center` asociado).
  - Emergencia `activa` registrada en BD.
  - Stub en `httpx.get` devolviendo HTTP `200` con `[{"lat": "-36.82699", "lon": "-73.04977", "display_name": "Concepción, Biobío, Chile"}]`.
- **Entrada**: `POST /org/center` con JSON `{"nombre": "Centro Concepción", "direccion": "O'Higgins 550", "zona": "Biobío", "horarioAtencion": "09:00-18:00", "emergencyId": "<emergency_id>"}` (sin `latitud`/`longitud`).
- **Pasos**:
  1. Enviar `POST /org/center` con el token Bearer de la organización.
  2. Verificar la invocación al stub de Nominatim.
  3. Consultar la tabla `centers` en BD por `organization_id`.
- **Resultados esperados**:
  - HTTP `201` con `latitud == -36.82699`, `longitud == -73.04977` y `emergencia.id == <emergency_id>`.
  - En BD (`centers`): existe exactamente 1 fila vinculada a la organización y emergencia con `estado == "activo"` y coordenadas persistidas.
  - Efecto lateral: el stub `httpx.get` fue invocado una vez con `countrycodes="cl"` y query `"O'Higgins 550, Biobío, Chile"`.

#### `IT-2` – Degradación elegante ante timeout de Nominatim y rechazo de emergencia cerrada
- **Integración**: `routers/org.py` → `org_service.create_center_for_organization` ↔ `geocoding_service.geocode` (`httpx`) ↔ BD (`centers`, `emergencies`)
- **Precondiciones/Fixture**:
  - Escenario A (timeout): usuario `org` autenticado sin centro y stub de `httpx.get` lanzando `httpx.TimeoutException("timeout")`.
  - Escenario B (error de regla): segunda organización autenticada intentando vincular una emergencia en estado `cerrada`.
- **Entrada**:
  - A: `POST /org/center` sin coordenadas (`{"nombre": "Centro Talcahuano", "direccion": "Colón 100", "zona": "Biobío"}`).
  - B: `POST /org/center` con `emergencyId` apuntando a una emergencia `cerrada`.
- **Pasos**:
  1. Ejecutar `POST /org/center` bajo el stub con timeout (Escenario A) y revisar BD `centers` y `GET /geocode?q=Colon`.
  2. Ejecutar `POST /org/center` con `emergencyId` de emergencia cerrada (Escenario B) y revisar BD `centers`.
- **Resultados esperados**:
  - Escenario A: HTTP `201` (el alta no se bloquea), `latitud is None` y `longitud is None` tanto en respuesta como en BD (`centers`); `GET /geocode` retorna HTTP `200` con `null`.
  - Escenario B: HTTP `422` (`"No puedes vincular tu centro a una emergencia cerrada"`); en BD **no** se crea ninguna fila en `centers` para la segunda organización.

---

### Integración 2: Respaldo documental de organización y storage S3 (`document_service` ↔ `storage_service` ↔ BD `organization_documents`)

#### `IT-3` – Generación de URL prefirmada S3, registro documental en BD y listado con descarga firmada
- **Integración**: `routers/org.py` → `document_service` ↔ `storage_service` (`boto3`) ↔ BD (`organization_documents`)
- **Precondiciones/Fixture**:
  - Usuario `org` autenticado con `Organization` creada.
  - Variables de entorno `S3_ENDPOINT_URL`, `S3_BUCKET_NAME`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` configuradas en el entorno del test.
  - Stub de `boto3.client` devolviendo `{"url": "https://s3.stub/bucket", "fields": {"key": "orgs/...", "policy": "abc"}}` en `generate_presigned_post` y `"https://s3.stub/download/doc.pdf"` en `generate_presigned_url`.
- **Entrada**:
  1. `POST /org/documents/upload-url` con `{"nombreArchivo": "estatutos.pdf", "tipo": "pdf"}`.
  2. `POST /org/documents` con `{"nombreArchivo": "estatutos.pdf", "objectKey": "<objectKey_retornada>", "tipo": "pdf"}`.
  3. `GET /org/documents`.
- **Pasos**:
  1. Solicitar la URL de subida firmada.
  2. Confirmar el guardado del documento con el `objectKey` generado.
  3. Listar los documentos de la organización y consultar `organization_documents` en BD.
- **Resultados esperados**:
  - Paso 1: HTTP `200` con `presignedPost.url` y `objectKey` con prefijo `orgs/<org_id>/` terminado en `_estatutos.pdf`.
  - Paso 2: HTTP `201` con `OrgDocumentDTO` y fila persistida en `organization_documents` (`organization_id`, `nombre_archivo="estatutos.pdf"`, `ruta=objectKey`, `tipo="pdf"`).
  - Paso 3: HTTP `200` con lista de 1 documento cuya `url` proviene del stub `generate_presigned_url`.

#### `IT-4` – Error 503 cuando S3 no está configurado o falla `ClientError` sin ensuciar la BD
- **Integración**: `routers/org.py` → `document_service` ↔ `storage_service` (`boto3`) ↔ BD (`organization_documents`)
- **Precondiciones/Fixture**:
  - Usuario `org` autenticado con `Organization` creada.
  - Variante A: `S3_ENDPOINT_URL` y `S3_BUCKET_NAME` ausentes (singleton `_s3_client` reseteado).
  - Variante B: S3 configurado con stub de `generate_presigned_post` lanzando `botocore.exceptions.ClientError`.
- **Entrada**: `POST /org/documents/upload-url` con `{"nombreArchivo": "rut.pdf", "tipo": "pdf"}`.
- **Pasos**:
  1. Invocar `POST /org/documents/upload-url` en Variante A y Variante B.
  2. Consultar `organization_documents` en BD y comprobar además `POST /org/documents` con `tipo: "exe"` (inválido).
- **Resultados esperados**:
  - Variantes A y B retornan HTTP `503`.
  - `POST /org/documents` con tipo inválido retorna HTTP `422`.
  - En BD (`organization_documents`): 0 registros insertados.

---

### Integración 3: Moderación administrativa de organizaciones y auditoría (`admin_service` ↔ `activity_service` ↔ BD `organizations` + `activity_log`)

#### `IT-5` – Aprobación y rechazo de organizaciones persisten estado y registran evento en `activity_log`
- **Integración**: `routers/admin.py` → `admin_service` ↔ `activity_service.record_activity` ↔ BD (`organizations`, `activity_log`)
- **Precondiciones/Fixture**:
  - Usuario `admin` autenticado.
  - Dos organizaciones en estado `pendiente`: `org_a` ("Fundación Sur") y `org_b` ("Agrupación Norte").
- **Entrada**:
  1. `POST /admin/orgs/{org_a.id}/approve`.
  2. `POST /admin/orgs/{org_b.id}/reject` con `{"motivo": "Documentación ilegible"}`.
  3. `GET /admin/activity` y `GET /admin/orgs/counts`.
- **Pasos**:
  1. Aprobar `org_a` y rechazar `org_b` como administrador.
  2. Consultar `GET /admin/activity` y `GET /admin/orgs/counts`.
  3. Verificar directamente las tablas `organizations` y `activity_log` en BD.
- **Resultados esperados**:
  - Ambas acciones retornan HTTP `200` (`{"success": true}`).
  - En BD (`organizations`): `org_a.estado == "activa"` y `org_b.estado == "rechazada"` con `motivo_rechazo == "Documentación ilegible"`.
  - Efecto lateral en BD (`activity_log`): existen 2 registros en la misma transacción (`ORG_APROBADA` vinculado a `org_a.id` y `ORG_RECHAZADA` vinculado a `org_b.id`), reflejados en `GET /admin/activity`, y `GET /admin/orgs/counts` reporta `activa: 1, rechazada: 1, pendiente: 0`.

#### `IT-6` – Transición de estado inválida (409) y organización inexistente (404) no generan eventos de auditoría
- **Integración**: `routers/admin.py` → `admin_service` ↔ `activity_service.record_activity` ↔ BD (`organizations`, `activity_log`)
- **Precondiciones/Fixture**:
  - Usuario `admin` autenticado.
  - Una organización en estado `activa` (`org_activa`) y un UUID inexistente.
- **Entrada**:
  - `POST /admin/orgs/{org_activa.id}/approve` (doble aprobación).
  - `POST /admin/orgs/{uuid_inexistente}/reject` con `{"motivo": "Prueba"}`.
- **Pasos**:
  1. Ejecutar ambas peticiones inválidas.
  2. Consultar tabla `organizations` y conteo de filas en `activity_log`.
- **Resultados esperados**:
  - Doble aprobación retorna HTTP `409`; UUID inexistente retorna HTTP `404`.
  - En BD: `org_activa.estado` permanece `"activa"` y `activity_log` tiene **0** filas nuevas (sin efectos laterales tras error).

---

### Integración 4: Ciclo completo de aporte, recepción y despacho de stock (`donation_service` ↔ `reception_service` ↔ `distribution_service` ↔ BD)

#### `IT-7` – Donación completa necesidad, recepción física suma stock y lote de distribución lo rebaja
- **Integración**: `routers/donation.py` + `routers/org.py` → `donation_service` ↔ `reception_service` ↔ `distribution_service` ↔ BD (`needs`, `donations`, `donation_items`, `distribution_lots`)
- **Precondiciones/Fixture**:
  - Organización con `Center` de tipo `ambos` y una `Need` activa de `insumo = "Agua embotellada"` con `cantidad_requerida = 10`, `cantidad_comprometida = 0`, `cantidad_recibida = 0`.
  - Donante autenticado (`role=donor`) y organización autenticada (`role=org`).
- **Entrada**:
  1. `POST /donations` (donante): `{"items": [{"needId": "<need_id>", "cantidad": 10}]}`.
  2. `POST /org/receptions/confirm` (org): `{"codigo": "<codigoSeguimiento>"}`.
  3. `POST /org/lots` (org): `{"insumoId": "<insumo_id>", "cantidad": 4, "tipo": "enviado_a_terreno", "destino": "Sector Penco"}`.
- **Pasos**:
  1. Donante compromete las 10 unidades; verificar estado de `Need` y `Donation` en BD.
  2. Organización lista pendientes (`GET /org/receptions/pending`) y confirma recepción con el código generado.
  3. Organización consulta stock (`GET /org/stock`), registra el lote de salida de 4 unidades y vuelve a consultar `GET /org/stock` y `distribution_lots` en BD.
- **Resultados esperados**:
  - Paso 1: HTTP `201`, código `CA-...`; en BD `Need.cantidad_comprometida == 10` y `Need.estado == "completada"` (cierre automático al 100%).
  - Paso 2: HTTP `200` (`estado == "recibido"`); en BD `Donation.estado == "recibido"`, `Donation.confirmado_at is not None`, `Need.cantidad_recibida == 10`.
  - Paso 3: `GET /org/stock` inicial muestra `cantidadDisponible == 10`; `POST /org/lots` retorna HTTP `201` con fila en `distribution_lots`; `GET /org/stock` posterior muestra `cantidadDisponible == 6`.

#### `IT-8` – Bloqueo de sobrestock (422), cancelación post-recepción (409) y exceso de despacho (422)
- **Integración**: `donation_service` ↔ `reception_service` ↔ `distribution_service` ↔ BD (`needs`, `donations`, `distribution_lots`)
- **Precondiciones/Fixture**:
  - Misma organización/centro con `Need` activa (`cantidad_requerida = 5`, `cantidad_comprometida = 3`, `cantidad_recibida = 3`) ligada a una `Donation` en estado `recibido` (`donation_recibida`).
- **Entrada**:
  1. `POST /donations` solicitando `cantidad: 3` (excede el cupo disponible de 2).
  2. `POST /donations/{donation_recibida.id}/cancel`.
  3. `POST /org/lots` intentando distribuir `cantidad: 4` (supera el stock disponible de 3).
- **Pasos**:
  1. Enviar las tres solicitudes inválidas secuencialmente.
  2. Inspeccionar en BD las tablas `needs`, `donations` y `distribution_lots`.
- **Resultados esperados**:
  - `POST /donations` retorna HTTP `422`; `Need.cantidad_comprometida` sigue en `3` y no se crea `Donation` ni `DonationItem`.
  - `POST /donations/{id}/cancel` retorna HTTP `409`; `Donation.estado` permanece `"recibido"`.
  - `POST /org/lots` retorna HTTP `422` (`"Stock insuficiente (disponible 3)"`); en BD hay `0` filas en `distribution_lots`.

---

## 3. Implementación

Los scripts y pruebas de integración viven en `chileaid-backend/tests/` (sin dependencias de UI ni contenedores externos):

| Archivo | Contenido |
|---|---|
| [conftest.py](../chileaid-backend/tests/conftest.py) | BD SQLite temporal limpia por prueba (`base_limpia`), cliente `TestClient`, reseteo de `_s3_client` y fixtures (`crear_usuario`, `crear_organizacion`, `crear_emergencia`, `crear_centro`, `crear_insumo`, `crear_necesidad`, `autenticar`) |
| [test_base_fixtures.py](../chileaid-backend/tests/integration/test_base_fixtures.py) | Prueba base de integración de autenticación (`/auth/me`) |
| [test_it_centro_geocoding.py](../chileaid-backend/tests/integration/test_it_centro_geocoding.py) | `IT-1` e `IT-2` (`org_service` ↔ `geocoding_service` con stub `httpx.get` ↔ BD `centers`) |
| [test_it_documentos_s3.py](../chileaid-backend/tests/integration/test_it_documentos_s3.py) | `IT-3` e `IT-4` (`document_service` ↔ `storage_service` con stub `boto3.client` ↔ BD `organization_documents`) |
| [test_it_admin_org_activity.py](../chileaid-backend/tests/integration/test_it_admin_org_activity.py) | `IT-5` e `IT-6` (`admin_service` ↔ `activity_service` ↔ BD `organizations` + `activity_log`) |
| [test_it_ciclo_donacion_stock.py](../chileaid-backend/tests/integration/test_it_ciclo_donacion_stock.py) | `IT-7` e `IT-8` (`donation_service` ↔ `reception_service` ↔ `distribution_service` ↔ BD `needs`/`donations`/`distribution_lots`) |

Cada caso valida:
1. **Respuesta HTTP/JSON** del controlador FastAPI (`status_code` y DTOs con alias camelCase).
2. **Estado persistido en BD** (consultas directas con SQLAlchemy tras `db.expire_all()` para evitar lecturas en caché).
3. **Efectos laterales** (eventos creados en `activity_log`, llamadas registradas en los stubs de `httpx` / `boto3`, cierre automático de necesidades y ausencia de mutaciones en caminos de error).

---

## 4. Evidencia Reproducible

### Comandos para levantar entorno y ejecutar pruebas

```bash
cd chileaid-backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt

# 1) Ejecutar solo las pruebas de integración
pytest -m integracion -v

# 2) Ejecutar la suite completa del backend con reporte de cobertura
pytest --cov --cov-report=term-missing
```

### Salida de `pytest -m integracion -v`

```text
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0
cachedir: .pytest_cache
rootdir: /home/nico/Documentos/Git/chileaid-pruebas/chileaid-backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0, bdd-9.0.1, cov-7.1.0
collecting ... 
collected 26 items / 17 deselected / 9 selected                                

tests/integration/test_base_fixtures.py::test_usuario_creado_puede_autenticarse PASSED [ 11%]
tests/integration/test_it_admin_org_activity.py::test_it_5_admin_aprueba_y_rechaza_orgs_con_auditoria_en_activity_log PASSED [ 22%]
tests/integration/test_it_admin_org_activity.py::test_it_6_transicion_invalida_409_y_org_inexistente_404_sin_auditoria PASSED [ 33%]
tests/integration/test_it_centro_geocoding.py::test_it_1_alta_centro_sin_coordenadas_geocodifica_y_persiste PASSED [ 44%]
tests/integration/test_it_centro_geocoding.py::test_it_2_degradacion_elegante_timeout_nominatim_y_rechazo_emergencia_cerrada PASSED [ 55%]
tests/integration/test_it_ciclo_donacion_stock.py::test_it_7_ciclo_completo_donacion_recepcion_y_lote_distribucion PASSED [ 66%]
tests/integration/test_it_ciclo_donacion_stock.py::test_it_8_bloqueo_sobrestock_422_cancelacion_recibida_409_y_stock_insuficiente_422 PASSED [ 77%]
tests/integration/test_it_documentos_s3.py::test_it_3_documentos_s3_presigned_url_guardado_y_listado PASSED [ 88%]
tests/integration/test_it_documentos_s3.py::test_it_4_error_s3_sin_config_o_client_error_no_ensucia_bd PASSED [100%]

================= 9 passed, 17 deselected, 5 warnings in 7.02s =================
```

### Salida de `pytest --cov --cov-report=term-missing`

```text
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0
rootdir: /home/nico/Documentos/Git/chileaid-pruebas/chileaid-backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0, bdd-9.0.1, cov-7.1.0
collecting ... 
collected 26 items                                                             

tests/integration/test_base_fixtures.py .                                [  3%]
tests/integration/test_it_admin_org_activity.py ..                       [ 11%]
tests/integration/test_it_centro_geocoding.py ..                         [ 19%]
tests/integration/test_it_ciclo_donacion_stock.py ..                     [ 26%]
tests/integration/test_it_documentos_s3.py ..                            [ 34%]
tests/steps/test_cu17_iniciar_sesion.py ......                           [ 57%]
tests/steps/test_estado_backend.py .                                     [ 61%]
tests/unit/test_auth_service.py ......                                   [ 84%]
tests/unit/test_security.py ....                                         [100%]

================================ tests coverage ================================
_______________ coverage: platform linux, python 3.12.3-final-0 ________________

Name                                   Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------------------
app/core/security.py                      20      0      0      0   100%
app/dependencies/auth.py                  41      9     10      5    73%   37, 41, 46-47, 51, 65, 87, 93-94
app/routers/admin.py                      69     14      0      0    80%   60, 81-82, 119-120, 129-130, 139, 148, 161, 170, 183, 194, 204
app/routers/auth.py                       36      7      4      1    75%   61-62, 82-83, 100-104
app/routers/center.py                     18      3      0      0    83%   41, 56, 64
app/routers/donation.py                   21      2      0      0    90%   36-37
app/routers/emergency.py                  10      1      0      0    90%   30
app/routers/org.py                        98     37     18      0    53%   86-92, 123, 132-138, 152, 161-164, 175, 185-197, 208-222, 232-245, 323
app/services/admin_service.py            124     76     30      1    36%   38-39, 77-95, 130, 144-151, 156-163, 172, 189-218, 229-249, 262-269, 279-289, 298-308, 319-338
app/services/auth_service.py              16      0      6      0   100%
app/services/center_service.py            63     44     16      0    24%   40-53, 63-65, 70-72, 81-83, 107-114, 128-138, 157-183, 193-211, 228-235
app/services/distribution_service.py      57     10     14      5    76%   76, 86, 112-126, 143, 150, 157
app/services/donation_service.py          88     26     34      9    63%   65->60, 67, 112-139, 165, 174-196, 219, 225, 247, 255-256, 268, 284->286
app/services/org_service.py              166    100     48      7    37%   62, 73, 75, 78, 99, 166, 189, 211, 250-272, 282-285, 299, 310, 326-356, 367-385, 400-436, 452, 469-470, 495-521, 542-582, 594-611
app/services/reception_service.py         36      5     12      5    79%   67, 112, 121, 127, 135
----------------------------------------------------------------------------------
TOTAL                                    863    334    192     33    56%
======================= 26 passed, 5 warnings in 15.57s ========================
```

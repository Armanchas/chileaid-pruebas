# Pruebas de Integración — ChileAid

Documento de diseño, estrategia y evidencia de las pruebas de integración a nivel de servicio y módulo del backend de **ChileAid** (asignatura *ICC735 - Pruebas de software*, actividades *08 - Pruebas de integración* y *Avance 03*).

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
5. **Integración 5**: Registro institucional/donante y perfiles (`routers/auth.py` + `routers/org.py` + `routers/donor.py` → `org_service` + `donor_service` + `activity_service`).
6. **Integración 6**: Vínculo centro↔emergencia, necesidades y consulta pública/mapa (`routers/org.py` + `routers/center.py` → `org_service` ↔ `center_service` + cascada de cierre).
7. **Integración 7**: Seguimiento paginado y cancelación de aporte con reapertura de necesidad (`routers/donation.py` → `donation_service` ↔ `reception_service` + `center_service`).
8. **Integración 8**: Catálogo maestro de insumos, métricas agregadas y ciclo de emergencias (`routers/admin.py` + `routers/stats.py` + `routers/emergency.py` → `admin_service` + `stats_service` + `org_service`).

### Matriz de trazabilidad (`CU-01` a `CU-20` → Pruebas de Integración)

| Caso de Uso | Descripción | Pruebas de Integración |
|---|---|---|
| `CU-01` | Registrar organización receptora | `IT-9`, `IT-10`, `IT-19` |
| `CU-02` | Validar organización receptora | `IT-5`, `IT-6`, `IT-18` |
| `CU-03` | Gestionar lista de necesidades | `IT-11`, `IT-12`, `test_cu03_router_necesidades` |
| `CU-04` | Consultar necesidades | `IT-11`, `IT-12` |
| `CU-05` | Comprometer aporte | `IT-7`, `IT-8`, `IT-13`, `IT-20` |
| `CU-06` | Hacer seguimiento de aporte | `IT-13`, `IT-14` |
| `CU-07` | Confirmar recepción de aporte | `IT-7`, `IT-8`, `test_cu07_confirmar_recepcion` |
| `CU-08` | Gestionar inventario | `IT-7`, `IT-8`, `test_cu08_inventario` |
| `CU-09` | Gestionar cuenta de usuario | `IT-9`, `IT-10` |
| `CU-10` | Localizar centros de acopio cercanos | `IT-1`, `IT-2`, `IT-11`, `IT-22` |
| `CU-11` | Visualizar información en el mapa | `IT-11`, `IT-12`, `IT-22` |
| `CU-12` | Gestionar catálogo global de insumos | `IT-15`, `IT-16` |
| `CU-13` | Visualizar métricas globales de la plataforma | `IT-5`, `IT-15`, `IT-16`, `IT-23` |
| `CU-14` | Gestionar perfil e información institucional | `IT-3`, `IT-4`, `IT-9`, `IT-10`, `IT-19` |
| `CU-15` | Registrar lotes de distribución y despachos | `IT-7`, `IT-8`, `IT-15`, `test_cu08_inventario` |
| `CU-16` | Registrar donante particular | `IT-9`, `IT-10` |
| `CU-17` | Iniciar sesión | `test_base_fixtures`, `IT-9`, `IT-17`, `IT-21` |
| `CU-18` | Cancelar aporte | `IT-13`, `IT-14` |
| `CU-19` | Gestionar emergencias | `IT-15`, `IT-16` |
| `CU-20` | Vincular centro a emergencia | `IT-1`, `IT-2`, `IT-11` |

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

### Integración 5: Registro de organizaciones/donantes y perfiles (`routers/auth.py` + `org_service` + `donor_service` + `activity_service`)

#### `IT-9` – Registro completo de organización y donante más consulta/edición de perfiles
- **Integración**: `routers/auth.py` + `routers/org.py` + `routers/donor.py` → `org_service` + `donor_service` + `activity_service` ↔ BD (`users`, `organizations`, `activity_log`)
- **Precondiciones/Fixture**: Base de datos limpia sin usuarios previos.
- **Entrada**:
  1. `POST /auth/register/org` con datos válidos (`region: "Biobío"`, `tipoCentro: "centro_acopio"`, `rut: "76.123.456-7"`).
  2. `POST /auth/login` + `GET /org/profile` + `PUT /org/profile` (cambio de contacto, email y región a `"Valparaíso"`).
  3. `POST /auth/register/donor` + `GET /auth/me` + `GET/PUT /me/donor`.
- **Pasos**:
  1. Registrar organización y verificar `User`, `Organization` y `ActivityLog` en BD.
  2. Iniciar sesión como organización y editar su perfil.
  3. Registrar donante, validar token en `/auth/me` y actualizar su perfil en `/me/donor`.
- **Resultados esperados**:
  - `POST /auth/register/org`: HTTP `201` (`{"success": true, "token": null}`), `Organization.estado == "pendiente"` y evento `ORG_REGISTRADA` en `activity_log`.
  - `PUT /org/profile`: HTTP `200`, actualiza `organizations.region` y `users.email` en BD.
  - `POST /auth/register/donor`: HTTP `201` con `access_token` (`role == "donor"` en `/auth/me`); `PUT /me/donor` persiste los nuevos datos en `users`.

#### `IT-10` – Rechazo de email duplicado (409) en registros y edición de perfiles sin alterar BD
- **Integración**: `routers/auth.py` + `routers/org.py` + `routers/donor.py` → `org_service` + `donor_service` ↔ BD (`users`, `organizations`, `activity_log`)
- **Precondiciones/Fixture**: Una organización (`ocupado-org@prueba.cl`) y un donante (`ocupado-donor@prueba.cl`) ya registrados.
- **Entrada**:
  1. `POST /auth/register/org` con `email: "ocupado-org@prueba.cl"`.
  2. `POST /auth/register/donor` con `email: "ocupado-org@prueba.cl"`.
  3. `PUT /me/donor` y `PUT /org/profile` intentando tomar el email del otro usuario.
- **Pasos**:
  1. Ejecutar las cuatro peticiones conflictivas.
  2. Verificar conteos y valores originales en `users`, `organizations` y `activity_log`.
- **Resultados esperados**:
  - Las cuatro peticiones responden HTTP `409`.
  - En BD no se crean usuarios/organizaciones nuevas, `activity_log` permanece en `0` filas y los nombres/contactos previos no mutan.

---

### Integración 6: Necesidades, consulta pública/mapa y vínculo con emergencia (`org_service` ↔ `center_service` ↔ BD)

#### `IT-11` – Vínculo centro↔emergencia, gestión de necesidades y consulta filtrada del mapa
- **Integración**: `routers/org.py` + `routers/center.py` → `org_service` ↔ `center_service` ↔ BD (`centers`, `needs`, `emergencies`, `insumos`)
- **Precondiciones/Fixture**: Organización con `Center` georreferenciado (`-36.7249, -73.1168`, región `"Biobío"`), una `Emergency` activa y dos insumos (`"Agua purificada"`, `"Frazada polar"`).
- **Entrada**: `PUT /org/center` (con `emergencyId`), `POST /org/needs`, `PUT /org/needs/{id}`, `GET /centers?region=Biobío&emergenciaId=...&orden=cobertura_asc`, `GET /centers/{id}`, `GET /centers/{id}/needs`, `PATCH /org/needs/{id}/cerrar`.
- **Pasos**:
  1. Vincular el centro a la emergencia activa (`PUT /org/center`).
  2. Crear dos necesidades y editar la segunda (`PUT /org/needs/{id}`).
  3. Consultar listado filtrado, detalle y necesidades activas del centro; luego cerrar manualmente una necesidad y volver a consultar `/centers/{id}/needs`.
- **Resultados esperados**:
  - `Center.emergency_id` se persiste en BD; `GET /centers` devuelve el centro con estado derivado `"critico"` y urgentes ordenadas (`["Agua purificada", "Frazada polar"]`).
  - Tras `PATCH /org/needs/{id}/cerrar`, la necesidad queda `"cerrada"` en BD y sale de `/centers/{id}/needs`.

#### `IT-12` – Errores de necesidades, cascada de cierre manual sobre donación pendiente y centro inexistente (404)
- **Integración**: `org_service` + `donation_service` + `center_service` ↔ BD (`needs`, `donations`, `donation_items`)
- **Precondiciones/Fixture**: Centro con necesidad activa (meta `10`) y una donación pendiente de `4` unidades comprometidas por un donante.
- **Entrada**: `POST /org/needs` duplicado del mismo insumo, `PUT /org/needs/{id}` con meta `2` (< comprometido), `PATCH /org/needs/{id}/cerrar`, edición/re-cierre posterior y `GET /centers/{uuid_inexistente}`.
- **Pasos**:
  1. Intentar duplicar necesidad activa y bajar meta por debajo de lo comprometido.
  2. Cerrar la necesidad con aporte pendiente asociado y verificar `donations`/`donation_items`/`needs` en BD.
  3. Intentar editar/cerrar la necesidad ya cerrada y consultar un centro inexistente.
- **Resultados esperados**:
  - Duplicado → `409`; meta menor a lo comprometido → `422`.
  - Cierre manual → `200` y cascada en BD: `DonationItem.activo == False`, `motivo_cancelacion == "cierre_necesidad"`, `Donation.estado == "cancelada"`, `Need.cantidad_comprometida == 0`.
  - Editar/re-cerrar necesidad cerrada → `409`; centro inexistente → `404`.

---

### Integración 7: Seguimiento y cancelación de aportes (`donation_service` ↔ `reception_service` + `center_service` ↔ BD)

#### `IT-13` – Seguimiento paginado y cancelación de aporte revierte cupo y reabre necesidad
- **Integración**: `routers/donation.py` + `routers/org.py` + `routers/center.py` → `donation_service` ↔ `reception_service` + `center_service` ↔ BD (`donations`, `donation_items`, `needs`)
- **Precondiciones/Fixture**: Centro con necesidad activa de meta `8`; donante y organización autenticados.
- **Entrada**: `POST /donations` (8 unidades), `GET /donations?limit=10&offset=0`, `GET /org/receptions/pending`, `POST /donations/{id}/cancel`.
- **Pasos**:
  1. Donante compromete el 100% (`Need` pasa a `completada`) y verifica su seguimiento paginado y la bandeja pendiente de la org.
  2. Donante cancela el aporte y se verifican BD, `/org/receptions/pending` y `/centers/{id}/needs`.
- **Resultados esperados**:
  - `GET /donations` entrega `total == 1` con código `CA-...` e ítem activo.
  - Tras cancelar (`200`): `Donation.estado == "cancelada"`, `DonationItem.motivo_cancelacion == "donante"`, `Need.cantidad_comprometida == 0`, `Need.estado == "activa"` (reabierta), desaparece de recepciones pendientes y reaparece en `/centers/{id}/needs`.

#### `IT-14` – Cancelación de donación ajena (404) y doble cancelación (409)
- **Integración**: `routers/donation.py` → `donation_service` ↔ BD (`donations`, `needs`)
- **Precondiciones/Fixture**: Donación pendiente de `4` unidades perteneciente a Donante A; segundo usuario Donante B autenticado.
- **Entrada**: `POST /donations/{id}/cancel` ejecutado por Donante B, luego dos veces por Donante A.
- **Pasos**:
  1. Donante B intenta cancelar la donación de Donante A.
  2. Donante A cancela su donación e intenta cancelarla nuevamente.
- **Resultados esperados**:
  - Cancelación ajena → HTTP `404` (sin mutar `Donation` ni `Need`).
  - Primera cancelación del dueño → `200`; segunda cancelación → `409` manteniendo `Need.cantidad_comprometida == 0`.

---

### Integración 8: Catálogo maestro, métricas globales y ciclo de emergencias (`admin_service` + `stats_service` + `org_service` ↔ BD)

#### `IT-15` – Alta/baja/reactivación de insumo, agregados de métricas y cierre de emergencia
- **Integración**: `routers/admin.py` + `routers/org.py` + `routers/stats.py` + `routers/emergency.py` → `admin_service` + `stats_service` + `org_service` ↔ BD (`insumos`, `emergencies`, `centers`, `donations`, `distribution_lots`)
- **Precondiciones/Fixture**: Usuarios `admin`, `org` (`activa`, tipo `ambos` con `Center`) y `donor`.
- **Entrada**: `POST/GET/DELETE /admin/catalog`, `GET /org/catalog/insumos`, `POST /admin/emergencies`, `GET /admin/stats`, `GET /stats`, `POST /admin/emergencies/{id}/close`.
- **Pasos**:
  1. Crear insumo, comprobar visibilidad en `/org/catalog/insumos`, dar de baja lógica (`DELETE`) y reactivar con el mismo nombre en minúsculas (`POST`).
  2. Crear emergencia, vincular centro, registrar 1 donación recibida + 1 cancelada + 1 lote de distribución y consultar `/admin/stats` y `/stats`.
  3. Cerrar la emergencia y consultar `/emergencies`, `/admin/stats` y `centers` en BD.
- **Resultados esperados**:
  - La reactivación conserva el UUID original del insumo.
  - `/admin/stats` y `/stats` excluyen la donación cancelada (`donacionesTotales == 1`, `aportes == 1`, `entregasRealizadas == 1`).
  - El cierre cambia `Emergency.estado` a `"cerrada"`, la retira de `/emergencies` y `Center.emergency_id` se mantiene como registro histórico.

#### `IT-16` – Errores de catálogo en uso, duplicado, cierre inválido y autorización RBAC (409/404/403)
- **Integración**: `routers/admin.py` → `dependencies/auth.py` + `admin_service` ↔ BD (`insumos`, `emergencies`, `needs`)
- **Precondiciones/Fixture**: Usuarios `admin` y `donor`; insumo `"Linternas"` usado por una `Need` activa y emergencia en estado `cerrada`.
- **Entrada**: Peticiones a `/admin/stats` y `/admin/catalog` como donante; alta duplicada `"LINTERNAS"` y `DELETE` sobre el insumo en uso como admin; `DELETE`/`close` sobre UUID inexistente y emergencia ya cerrada.
- **Pasos**:
  1. Verificar rechazo de rol `donor` en rutas `/admin/*`.
  2. Intentar duplicar insumo activo, borrar insumo en uso y operar sobre registros cerrados/inexistentes.
- **Resultados esperados**:
  - Acceso de donante → `403`; insumo duplicado (*case-insensitive*) o en uso por `Need` activa → `409`; emergencia cerrada → `409`; inexistentes → `404`; `insumo.activo` permanece `True`.

---

### Integración 9: Autenticación por rol y autorización RBAC (`routers/auth.py` + `auth_service` + `dependencies/auth.py`)

#### `IT-17` – Inicio de sesión para los tres roles y acceso a endpoints protegidos
- **Integración**: `routers/auth.py` → `auth_service.iniciar_sesion` + `dependencies/auth.py` ↔ BD (`users`, `organizations`)
- **Precondiciones/Fixture**: Cuentas registradas como `donor`, `org` (con `Organization` activa asociada) y `admin`.
- **Entrada**: `POST /auth/login` para cada rol, seguido de `GET /auth/me` y una ruta protegida propia (`GET /donations`, `GET /org/profile`, `GET /admin/stats`).
- **Pasos**:
  1. Autenticar cada rol y verificar los claims resueltos por `/auth/me` (`role`, `organizationId`).
  2. Consultar un recurso protegido de cada rol con el token emitido.
- **Resultados esperados**:
  - Login y `/auth/me` responden HTTP `200`; `org` resuelve `organizationId` desde BD y cada rol accede con `200` a su ruta protegida.

#### `IT-21` – Errores de autenticación (401) y aislamiento entre roles (403)
- **Integración**: `routers/auth.py` → `auth_service` + `dependencies/auth.py` ↔ BD (`users`)
- **Precondiciones/Fixture**: Un usuario `donor` registrado.
- **Entrada**: `POST /auth/login` con contraseña errónea y con email inexistente; `GET /auth/me` con token alterado; `GET /admin/stats` con token `donor`.
- **Pasos**:
  1. Enviar credenciales inválidas y comprobar mensaje genérico anti-enumeración.
  2. Consultar `/auth/me` con token inválido y `/admin/stats` con token de donante.
- **Resultados esperados**:
  - Credenciales erróneas → HTTP `401` (`"Email o contraseña incorrectos"`); token alterado → `401`; rol cruzado → `403`.

---

### Integración 10: Mapa y métricas derivadas de flujos reales (`center_service` + `stats_service` + `activity_service` ↔ BD)

#### `IT-22` – Estado de saturación del mapa según aportes reales y centros sin coordenadas
- **Integración**: `routers/donation.py` + `routers/center.py` → `donation_service` ↔ `center_service` (`_cobertura`, `_center_estado`, `filter_centers`) ↔ BD (`centers`, `needs`, `donations`)
- **Precondiciones/Fixture**:
  - Organización de `Biobío` con tres centros georreferenciados vinculados a una emergencia activa, cada uno con una necesidad (metas 100, 100 y 40), y un cuarto centro sin coordenadas.
  - Organización de `Maule` con un centro georreferenciado.
  - Donante autenticado.
- **Entrada**: `POST /donations` por 1 unidad (centro B) y por 40 unidades (centro C); `GET /centers` con `region`, `emergenciaId`, `estado` y `orden`.
- **Pasos**:
  1. Comprometer los aportes por la API.
  2. Consultar el mapa filtrado por región y emergencia.
  3. Filtrar por `estado=critico`, ordenar por `cobertura_asc` y filtrar por una región sin centros.
  4. Consultar el listado y el detalle del centro sin coordenadas.
- **Resultados esperados**:
  - Centro A: cobertura `0` y estado `critico`; centro B: `1` y `en_capacidad`; centro C: `100` y `cerrado`, sin necesidades urgentes.
  - El filtro por región y emergencia excluye al centro de `Maule` y al centro sin emergencia; `estado=critico` devuelve solo los centros con cobertura 0; el orden es ascendente por cobertura; `Atacama` devuelve `[]`.
  - El centro sin coordenadas sigue en el listado con `latitud` y `longitud` nulas y su detalle responde `200`.

#### `IT-23` – Métricas globales y feed de actividad calculados sobre los flujos reales
- **Integración**: `routers/auth.py` + `routers/admin.py` + `routers/donation.py` + `routers/org.py` → `org_service`, `admin_service`, `donation_service`, `reception_service`, `distribution_service` → `stats_service` + `activity_service` ↔ BD
- **Precondiciones/Fixture**: Administrador autenticado sobre una base vacía; un evento de actividad con fecha de hace tres días.
- **Entrada**: `POST /auth/register/org`, `POST /admin/orgs/{id}/approve`, dos `POST /donations`, `POST /donations/{id}/cancel`, `POST /org/receptions/confirm`, `POST /org/lots`; luego `GET /admin/stats`, `GET /admin/activity` y `GET /stats`.
- **Pasos**:
  1. Comprobar métricas en cero y feed vacío antes de operar.
  2. Registrar una organización y aprobarla desde el panel.
  3. Comprometer dos aportes, cancelar uno, confirmar la recepción del otro y registrar un lote de salida.
  4. Consultar las métricas del administrador, el feed y las métricas públicas.
- **Resultados esperados**:
  - Base vacía: todas las métricas en `0` y feed `[]`.
  - Tras el registro, `organizacionesPendientes == 1`; tras aprobar, el feed muestra los eventos nuevos antes que el evento antiguo.
  - Métricas finales: 2 organizaciones activas, 0 pendientes, 1 donación (la cancelada no cuenta), 1 en los últimos 7 días, 1 emergencia activa, 1 centro operativo y 1 entrega. `/stats` entrega 1 centro, 1 donante, 1 aporte y 1 emergencia.

---

## 3. Implementación

Los scripts y pruebas de integración viven en `chileaid-backend/tests/` (sin dependencias de UI ni contenedores externos):

| Archivo | Contenido |
|---|---|
| [conftest.py](../chileaid-backend/tests/conftest.py) | BD SQLite temporal limpia por prueba (`base_limpia`), cliente `TestClient`, reseteo de `_s3_client` y fixtures (`crear_usuario`, `crear_organizacion`, `crear_emergencia`, `crear_centro`, `crear_insumo`, `crear_necesidad`, `autenticar`) |
| [test_base_fixtures.py](../chileaid-backend/tests/integration/test_base_fixtures.py) | Prueba base de integración de autenticación (`/auth/me`, `CU-17`) |
| [test_cu03_router_necesidades.py](../chileaid-backend/tests/integration/test_cu03_router_necesidades.py) | Pruebas de integración API para necesidades y catálogo de organización (`CU-03`) |
| [test_cu07_confirmar_recepcion.py](../chileaid-backend/tests/integration/test_cu07_confirmar_recepcion.py) | Pruebas de integración API para recepción de aportes (`CU-07`) |
| [test_cu08_inventario.py](../chileaid-backend/tests/integration/test_cu08_inventario.py) | Pruebas de integración API para inventario, stock y lotes (`CU-08`, `CU-15`) |
| [test_it_centro_geocoding.py](../chileaid-backend/tests/integration/test_it_centro_geocoding.py) | `IT-1` e `IT-2` (`org_service` ↔ `geocoding_service` con stub `httpx.get` ↔ BD `centers`) |
| [test_it_documentos_s3.py](../chileaid-backend/tests/integration/test_it_documentos_s3.py) | `IT-3` e `IT-4` (`document_service` ↔ `storage_service` con stub `boto3.client` ↔ BD `organization_documents`) |
| [test_it_admin_org_activity.py](../chileaid-backend/tests/integration/test_it_admin_org_activity.py) | `IT-5` e `IT-6` (`admin_service` ↔ `activity_service` ↔ BD `organizations` + `activity_log`) |
| [test_it_ciclo_donacion_stock.py](../chileaid-backend/tests/integration/test_it_ciclo_donacion_stock.py) | `IT-7` e `IT-8` (`donation_service` ↔ `reception_service` ↔ `distribution_service` ↔ BD `needs`/`donations`/`distribution_lots`) |
| [test_it_registro_perfiles.py](../chileaid-backend/tests/integration/test_it_registro_perfiles.py) | `IT-9` e `IT-10` (`routers/auth` + `org_service` + `donor_service` + `activity_service` ↔ BD `users`/`organizations`/`activity_log`) |
| [test_it_necesidades_consulta_mapa.py](../chileaid-backend/tests/integration/test_it_necesidades_consulta_mapa.py) | `IT-11` e `IT-12` (`org_service` ↔ `center_service` + cascada de cierre manual ↔ BD `centers`/`needs`/`donations`) |
| [test_it_seguimiento_cancelacion.py](../chileaid-backend/tests/integration/test_it_seguimiento_cancelacion.py) | `IT-13` e `IT-14` (`donation_service` ↔ `reception_service` + `center_service` ↔ BD `donations`/`needs`) |
| [test_it_catalogo_metricas_emergencias.py](../chileaid-backend/tests/integration/test_it_catalogo_metricas_emergencias.py) | `IT-15` e `IT-16` (`admin_service` + `stats_service` + `org_service` ↔ BD `insumos`/`emergencies`/`distribution_lots`) |
| [test_it_autenticacion.py](../chileaid-backend/tests/integration/test_it_autenticacion.py) | `IT-17` e `IT-21` (`routers/auth` + `auth_service` + `dependencies/auth` ↔ BD `users`/`organizations`) |
| [test_cu02_acceso_organizaciones.py](../chileaid-backend/tests/integration/test_cu02_acceso_organizaciones.py) | `IT-18`: permisos por estado y desactivación/reactivación con el mismo token |
| [test_cu01_documentos_registro.py](../chileaid-backend/tests/integration/test_cu01_documentos_registro.py) | `IT-19`: perfil y documentos de organizaciones pendientes; rechazo de accesos y archivos ajenos |
| [test_cu05_conflicto_concurrencia.py](../chileaid-backend/tests/integration/test_cu05_conflicto_concurrencia.py) | `IT-20`: conflictos de concurrencia, reintento y respuesta 409 sin guardar el aporte rechazado |
| [test_it_mapa_saturacion.py](../chileaid-backend/tests/integration/test_it_mapa_saturacion.py) | `IT-22`: saturación del mapa según aportes reales, filtros combinados y centros sin coordenadas (`CU-10`, `CU-11`) |
| [test_it_metricas_flujos_reales.py](../chileaid-backend/tests/integration/test_it_metricas_flujos_reales.py) | `IT-23`: métricas globales y feed de actividad calculados sobre registro, aprobación, aportes, recepción y lotes (`CU-13`) |

Cada caso valida:
1. **Respuesta HTTP/JSON** del controlador FastAPI (`status_code` y DTOs con alias camelCase).
2. **Estado persistido en BD** (consultas directas con SQLAlchemy tras `db.expire_all()` para evitar lecturas en caché).
3. **Efectos laterales** (eventos creados en `activity_log`, llamadas registradas en los stubs de `httpx` / `boto3`, cascada de cierre de necesidad, reapertura de necesidades al cancelar y ausencia de mutaciones en caminos de error).

---

## 4. Evidencia Reproducible

### Comandos para levantar entorno y ejecutar pruebas

```bash
cd chileaid-backend
python3 -m venv .venv
source .venv/bin/activate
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
collected 152 items / 113 deselected / 39 selected                             

tests/integration/test_base_fixtures.py::test_usuario_creado_puede_autenticarse PASSED [  2%]
tests/integration/test_cu03_router_necesidades.py::test_organizacion_sin_centro_recibe_404[get-/org/center-None] PASSED [  5%]
tests/integration/test_cu03_router_necesidades.py::test_organizacion_sin_centro_recibe_404[post-/org/needs-cuerpo1] PASSED [  7%]
tests/integration/test_cu03_router_necesidades.py::test_organizacion_sin_centro_recibe_404[put-/org/needs/67e5eca0-cc0d-4ab3-88ee-6014de6433e4-cuerpo2] PASSED [ 10%]
tests/integration/test_cu03_router_necesidades.py::test_organizacion_sin_centro_recibe_404[patch-/org/needs/8cd2236e-af83-4d3c-b19b-e2ee3ecb50b1/cerrar-None] PASSED [ 12%]
tests/integration/test_cu03_router_necesidades.py::test_listar_necesidades_sin_centro_devuelve_lista_vacia PASSED [ 15%]
tests/integration/test_cu03_router_necesidades.py::test_crear_necesidad_con_insumo_inexistente_404 PASSED [ 17%]
tests/integration/test_cu03_router_necesidades.py::test_necesidad_de_otro_centro_no_se_edita_ni_se_cierra PASSED [ 20%]
tests/integration/test_cu03_router_necesidades.py::test_listar_necesidades_y_centro_con_totales PASSED [ 23%]
tests/integration/test_cu03_router_necesidades.py::test_catalogo_lista_solo_insumos_activos PASSED [ 25%]
tests/integration/test_cu03_router_necesidades.py::test_cerrar_necesidad_y_segundo_cierre_409 PASSED [ 28%]
tests/integration/test_cu03_router_necesidades.py::test_donante_no_gestiona_necesidades PASSED [ 30%]
tests/integration/test_cu07_confirmar_recepcion.py::test_tc_cu07_01_confirmacion_exitosa_pasa_a_recibida_y_sube_lo_recibido PASSED [ 33%]
tests/integration/test_cu07_confirmar_recepcion.py::test_tc_cu07_02_codigo_invalido_404_y_codigo_de_otro_centro_403 PASSED [ 35%]
tests/integration/test_cu07_confirmar_recepcion.py::test_tc_cu07_03_segunda_confirmacion_409_y_no_se_suma_dos_veces PASSED [ 38%]
tests/integration/test_cu07_confirmar_recepcion.py::test_tc_cu07_extra_no_confirmar_donacion_cancelada PASSED [ 41%]
tests/integration/test_cu07_confirmar_recepcion.py::test_tc_cu07_listar_recepciones_pendientes PASSED [ 43%]
tests/integration/test_cu08_inventario.py::test_tc_cu08_01_stock_igual_a_lo_recibido_menos_lo_distribuido PASSED [ 46%]
tests/integration/test_cu08_inventario.py::test_tc_cu08_02_rol_sin_permiso_recibe_403 PASSED [ 48%]
tests/integration/test_cu08_inventario.py::test_tc_cu08_03_stock_cero_sigue_en_lista_y_despachar_mas_da_422 PASSED [ 51%]
tests/integration/test_cu08_inventario.py::test_tc_cu08_extra_no_permitir_despacho_desde_centro_cerrado PASSED [ 53%]
tests/integration/test_it_admin_org_activity.py::test_it_5_admin_aprueba_y_rechaza_orgs_con_auditoria_en_activity_log PASSED [ 56%]
tests/integration/test_it_admin_org_activity.py::test_it_6_transicion_invalida_409_y_org_inexistente_404_sin_auditoria PASSED [ 58%]
tests/integration/test_it_autenticacion.py::test_it_17_login_por_rol_y_acceso_a_rutas_protegidas PASSED [ 61%]
tests/integration/test_it_autenticacion.py::test_it_18_errores_login_401_token_invalido_y_rol_cruzado_403 PASSED [ 64%]
tests/integration/test_it_catalogo_metricas_emergencias.py::test_it_15_catalogo_maestro_metricas_agregadas_y_ciclo_emergencia PASSED [ 66%]
tests/integration/test_it_catalogo_metricas_emergencias.py::test_it_16_errores_catalogo_en_uso_duplicado_emergencia_y_rbacs PASSED [ 69%]
tests/integration/test_it_centro_geocoding.py::test_it_1_alta_centro_sin_coordenadas_geocodifica_y_persiste PASSED [ 71%]
tests/integration/test_it_centro_geocoding.py::test_it_2_degradacion_elegante_timeout_nominatim_y_rechazo_emergencia_cerrada PASSED [ 74%]
tests/integration/test_it_ciclo_donacion_stock.py::test_it_7_ciclo_completo_donacion_recepcion_y_lote_distribucion PASSED [ 76%]
tests/integration/test_it_ciclo_donacion_stock.py::test_it_8_bloqueo_sobrestock_422_cancelacion_recibida_409_y_stock_insuficiente_422 PASSED [ 79%]
tests/integration/test_it_documentos_s3.py::test_it_3_documentos_s3_presigned_url_guardado_y_listado PASSED [ 82%]
tests/integration/test_it_documentos_s3.py::test_it_4_error_s3_sin_config_o_client_error_no_ensucia_bd PASSED [ 84%]
tests/integration/test_it_necesidades_consulta_mapa.py::test_it_11_vinculo_centro_emergencia_necesidades_y_consulta_publica_mapa PASSED [ 87%]
tests/integration/test_it_necesidades_consulta_mapa.py::test_it_12_errores_necesidades_cascada_cierre_y_centro_inexistente PASSED [ 89%]
tests/integration/test_it_registro_perfiles.py::test_it_9_registro_org_donante_y_edicion_de_perfiles PASSED [ 92%]
tests/integration/test_it_registro_perfiles.py::test_it_10_errores_email_duplicado_en_registro_y_perfiles PASSED [ 94%]
tests/integration/test_it_seguimiento_cancelacion.py::test_it_13_seguimiento_paginado_y_cancelacion_reabre_necesidad PASSED [ 97%]
tests/integration/test_it_seguimiento_cancelacion.py::test_it_14_errores_cancelacion_ajena_404_y_doble_cancelacion_409 PASSED [100%]

===================== 39 passed, 113 deselected in 28.90s ======================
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
collected 150 items                                                            

tests/integration/test_base_fixtures.py .                                [  0%]
tests/integration/test_it_admin_org_activity.py ..                       [  2%]
tests/integration/test_it_catalogo_metricas_emergencias.py ..            [  3%]
tests/integration/test_it_centro_geocoding.py ..                         [  4%]
tests/integration/test_it_ciclo_donacion_stock.py ..                     [  6%]
tests/integration/test_it_documentos_s3.py ..                            [  7%]
tests/integration/test_it_necesidades_consulta_mapa.py ..                [  8%]
tests/integration/test_it_registro_perfiles.py ..                        [ 10%]
tests/integration/test_it_seguimiento_cancelacion.py ..                  [ 11%]
tests/steps/test_cu01_registrar_organizacion.py ...                      [ 13%]
tests/steps/test_cu03_gestionar_necesidades.py ...                       [ 15%]
tests/steps/test_cu04_consultar_necesidades.py ...                       [ 17%]
tests/steps/test_cu05_comprometer_aporte.py ...                          [ 19%]
tests/steps/test_cu07_confirmar_recepcion_steps.py ...                   [ 21%]
tests/steps/test_cu08_gestionar_inventario.py ...                        [ 23%]
tests/steps/test_cu17_iniciar_sesion.py ......                           [ 27%]
tests/steps/test_cu19_gestionar_emergencias.py ...                       [ 29%]
tests/steps/test_estado_backend.py .                                     [ 30%]
tests/unit/test_auth_service.py ......                                   [ 34%]
tests/unit/test_cu01_registro.py ..................                      [ 46%]
tests/unit/test_cu01_rut_opcional.py ......                              [ 50%]
tests/unit/test_cu03_necesidades.py ..........                           [ 56%]
tests/unit/test_cu03_router_necesidades.py ...........                   [ 64%]
tests/unit/test_cu04_consulta.py ...........                             [ 71%]
tests/unit/test_cu05_aporte.py .......................                   [ 86%]
tests/unit/test_cu07_confirmar_recepcion.py .....                        [ 90%]
tests/unit/test_cu08_inventario.py ....                                  [ 92%]
tests/unit/test_cu19_emergencias.py .......                              [ 97%]
tests/unit/test_security.py ....                                         [100%]

================================ tests coverage ================================
_______________ coverage: platform linux, python 3.12.3-final-0 ________________

Name                                   Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------------------
app/core/security.py                      20      0      0      0   100%
app/dependencies/auth.py                  41      8     10      4    76%   37, 41, 46-47, 51, 87, 93-94
app/routers/admin.py                      69      7      0      0    90%   81-82, 119-120, 129-130, 139
app/routers/auth.py                       36      3      4      1    85%   98-102
app/routers/center.py                     18      0      0      0   100%
app/routers/content.py                    17      4      0      0    76%   25, 31, 37, 43
app/routers/donation.py                   21      0      0      0   100%
app/routers/donor.py                      15      0      0      0   100%
app/routers/emergency.py                  10      0      0      0   100%
app/routers/geocode.py                    13      1      2      1    87%   34
app/routers/org.py                        98      1     18      1    98%   134
app/services/activity_service.py          12      0      0      0   100%
app/services/admin_service.py            126     23     30      1    81%   38-39, 77-95, 130, 144-151, 156-163
app/services/auth_service.py              16      0      6      0   100%
app/services/center_service.py            64      0     16      0   100%
app/services/content_service.py           10      4      0      0    60%   20, 33, 75, 154
app/services/distribution_service.py      59      6     16      6    84%   77, 87, 115, 145, 158, 165
app/services/document_service.py          30      0      2      0   100%
app/services/donation_service.py          90      1     34      1    98%   187
app/services/donor_service.py             19      0      4      1    96%   42->56
app/services/geo_service.py                4      0      0      0   100%
app/services/geocoding_service.py         31      5      4      2    80%   51, 67, 76-78
app/services/org_service.py              167      7     48     10    92%   73, 75, 166, 211, 252, 263->270, 265, 436->431, 502, 511->524
app/services/reception_service.py         39      2     14      2    92%   67, 137
app/services/stats_service.py             18      0      0      0   100%
app/services/storage_service.py           26      3      4      0    90%   59-61
----------------------------------------------------------------------------------
TOTAL                                   1079     75    212     30    91%
======================== 150 passed in 62.96s (0:01:02) ========================
```

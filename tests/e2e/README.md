# Pruebas E2E — ChileAid (Cypress)

Pruebas de extremo a extremo que recorren la interfaz de ChileAid como lo haría
el usuario real y verifican, por la API, que el efecto quedó registrado en el
backend. Corren contra el sistema completo levantado con Docker Compose.

## Escenarios

Siguen el ciclo de vida de un aporte (caso positivo, negativo y límite):

| ID | Escenario | Caso de prueba | Spec |
|---|---|---|---|
| E2E-1 | Donante compromete un aporte y lo ve en su seguimiento | TC-CU05-01 | `e2e_1_donacion.cy.js` |
| E2E-2 | Organización confirma la recepción con el código de seguimiento | TC-CU07-01 | `e2e_2_recepcion.cy.js` |
| E2E-3 | Aporte que supera lo que falta es rechazado | TC-CU05-02 | `e2e_3_sobrestock.cy.js` |
| E2E-4 | Aporte que completa la meta y luego se cancela | TC-CU05-03 | `e2e_4_cancelacion.cy.js` |
| E2E-6 | Alta, acreditación y aprobación de una organización | CU-01, CU-02, CU-14 | `e2e_6_alta_organizacion.cy.js` |
| E2E-11 | Administración: catálogo de insumos, emergencias y métricas del panel | CU-12, CU-13, CU-19 | `e2e_11_administracion.cy.js` |

## Requisitos

- Docker y Docker Compose.
- Node.js 22 o 24 y npm 10.1 o superior.
- Google Chrome.

## Cómo ejecutar

**1. Levantar el sistema** (desde la raíz del repositorio):

```bash
cp .env.ejemplo .env
# En .env: CORS_ORIGINS=http://localhost:3000,
#          NUXT_PUBLIC_API_BASE=http://localhost:8000
#          y una contraseña en SEED_DEFAULT_PASSWORD
docker compose up -d --build
```

El frontend queda en http://localhost:3000 y la API en http://localhost:8000.
El servicio `seed` carga los datos de prueba y termina (`Exited (0)`).

**2. Instalar Cypress y configurar la contraseña** (desde `tests/e2e/`):

```bash
cd tests/e2e
npm install
cp cypress.env.example.json cypress.env.json
# En cypress.env.json: SEED_PASSWORD = el mismo valor de SEED_DEFAULT_PASSWORD
```

`cypress.env.json` no se versiona. También se puede usar la variable de entorno
`CYPRESS_SEED_PASSWORD`.

**3. Ejecutar:**

```bash
npm run cy:run            # headless en Chrome: graba video y genera el reporte
npm run cy:run:evidencia  # igual, con pausas para que el video se pueda seguir
npm run cy:run:ventana    # igual que evidencia, pero mostrando la ventana de Chrome
npm run cy:open           # modo interactivo, para desarrollar y depurar
```

## Resultados

| Salida | Ubicación |
|---|---|
| Videos (uno por spec) | `cypress/videos/` |
| Capturas de pantalla de fallos | `cypress/screenshots/` |
| Reporte HTML con videos embebidos | `cypress/reports/index.html` |

Los resultados se regeneran en cada ejecución y no se versionan.

## Datos de prueba

Las cuentas las crea el seed del backend (`chileaid-backend/seed.py`):

| Actor | Cuenta |
|---|---|
| Administrador | `admin@chileaid.cl` |
| Donante | `pedro.soto@gmail.com` |
| Organización | `municipalidad.concepcion@chileaid.cl` (Centro de Acopio Municipalidad de Concepción) |

Cada escenario consulta el estado actual de la necesidad antes de actuar, así
que la suite puede ejecutarse varias veces seguidas. Para volver a los datos
iniciales del seed:

```bash
docker compose down -v && docker compose up -d
```

## Notas

- El login de la API admite 5 intentos por minuto por IP. Los tests inician
  sesión por la API una sola vez por corrida y reutilizan la sesión
  (`cy.session`), salvo E2E-1, que prueba el formulario de login real. Si el
  límite se alcanza, el login por API espera un minuto y reintenta; aun así,
  conviene esperar un minuto entre dos ejecuciones seguidas de la suite.
- Cypress no levanta el sistema: `docker compose up` debe estar corriendo antes
  de ejecutar las pruebas.
- E2E-6 crea una organización con correo único e inicia sesión como administrador desde el formulario.
- E2E-6 requiere almacenamiento S3 configurado con CORS para el origen del frontend.

# Pruebas de carga y estrés con Grafana k6

Pruebas de rendimiento sobre el flujo de un donante en ChileAid, con [Grafana k6](https://grafana.com/oss/k6/).

## Flujo que se prueba

Cada iteración elige un tipo de usuario al azar, con esta proporción:

| Usuario | Peso | Recorrido |
|---|---|---|
| Donante | 70 % | Se registra (`POST /auth/register/donor`, que devuelve el token y evita el login limitado), consulta centros y su detalle, compromete un aporte (`POST /donations`), revisa sus donaciones, y consulta las necesidades del centro, `/stats` y `/emergencies` |
| Organización | 20 % | Consulta su centro y necesidades, lista las recepciones pendientes, confirma una (`POST /org/receptions/confirm`), revisa el inventario, registra un lote de salida (`POST /org/lots`) y lista los lotes |
| Administrador | 10 % | Consulta métricas, actividad, organizaciones y su conteo, catálogo de insumos y emergencias |

En `setup` se inician las sesiones de la organización y del administrador (2 logins) y la organización crea una necesidad con una meta muy alta, para que los aportes no agoten el cupo y devuelvan 422.

El login queda fuera del mix porque está limitado a 5 intentos por minuto por IP. El escenario `login` lo comprueba aparte: 7 intentos seguidos, de los que se espera que pasen los primeros y el resto reciba 429.

## Escenarios

| Escenario | Qué hace | Duración |
|---|---|---|
| `load` | De 2 a 30 iteraciones por segundo, y baja | 7 min |
| `stress` | De 0 a 200 usuarios simultáneos, para buscar el punto de quiebre | 5 min |
| `recovery` | 5 usuarios, para comprobar que el sistema se recupera | 1 min |
| `login` | 7 intentos de login seguidos, para comprobar el límite de 5 por minuto | segundos |
| `humo` | 1 usuario, un recorrido de cada tipo (solo para verificar el script) | segundos |

Criterios en `load` y `recovery`: menos de 1 % de errores y el 95 % de las respuestas en menos de 800 ms. En `stress` no hay criterio: se observa dónde se degrada.

Métricas propias: `registro_donante_duration`, `consulta_centros_duration`, `donacion_duration`, `login_duration`, `recepcion_duration`, `lote_duration`, `admin_consulta_duration` y los contadores `errors` y `login_bloqueados`.

## Requisitos

- ChileAid levantado con `docker compose up -d --build` (API en `http://localhost:8000`).
- Docker. No hace falta instalar k6: se usa la imagen `grafana/k6`.
- La contraseña de las cuentas del seed (`SEED_DEFAULT_PASSWORD` del `.env`).

## Ejecutar

Desde la raíz del repositorio:

```bash
set -a; . ./.env; set +a
mkdir -p performance/resultados

# Prueba de humo
docker run --rm --user "$(id -u):$(id -g)" --network host -v "$(pwd)/performance:/scripts" \
  -e SEED_PASSWORD="$SEED_DEFAULT_PASSWORD" -e ESCENARIO=humo \
  grafana/k6 run /scripts/k6-load-test.js

# Carga, estrés y recuperación seguidos (unos 16 minutos)
docker run --rm --user "$(id -u):$(id -g)" --network host -v "$(pwd)/performance:/scripts" \
  -e SEED_PASSWORD="$SEED_DEFAULT_PASSWORD" \
  -e K6_WEB_DASHBOARD=true \
  -e K6_WEB_DASHBOARD_EXPORT=/scripts/resultados/reporte.html \
  grafana/k6 run /scripts/k6-load-test.js
```

Para ejecutar solo un escenario, agregar `-e ESCENARIO=load` (o `stress`, `recovery`, `login`).

## CPU y memoria

En otra terminal, antes de empezar, y detenerlo con `Ctrl+C` al terminar:

```bash
./performance/monitor-recursos.sh performance/resultados/recursos.csv
```

Registra cada pocos segundos el uso de CPU y memoria del backend y de la base de datos.

## Grafana

Para ver las métricas en vivo se levanta Grafana con Prometheus. Los tiempos de k6 llegan por *remote write* y el uso de CPU y memoria lo publica `exportar-recursos.sh` (lee `docker stats`).

```bash
docker compose -f performance/grafana/docker-compose.yml up -d
./performance/grafana/exportar-recursos.sh      # en otra terminal; Ctrl+C al terminar
```

Las pruebas se ejecutan igual que antes, agregando la salida a Prometheus:

```bash
docker run --rm --user "$(id -u):$(id -g)" --network host -v "$(pwd)/performance:/scripts" \
  -e SEED_PASSWORD="$SEED_DEFAULT_PASSWORD" \
  -e K6_PROMETHEUS_RW_SERVER_URL=http://localhost:9090/api/v1/write \
  -e K6_PROMETHEUS_RW_TREND_STATS='p(50),p(95),p(99),avg,max' \
  grafana/k6 run -o experimental-prometheus-rw /scripts/k6-load-test.js
```

El dashboard "ChileAid - Pruebas de carga y estrés" está en `http://localhost:3001` (usuario `admin`, clave `admin`, solo local). Muestra latencia p50, p95 y p99 por endpoint, solicitudes por segundo, usuarios virtuales, errores y CPU y memoria por servicio.

Para apagarlo: `docker compose -f performance/grafana/docker-compose.yml down` (con `-v` borra también las métricas guardadas).

## Resultados

| Archivo | Contenido |
|---|---|
| `resultados/reporte.html` | Gráficos de tiempos, solicitudes por segundo y errores |
| `resultados/recursos.csv` | CPU y memoria por contenedor |

La carpeta `resultados/` no se versiona.

## Después de probar

Las pruebas crean donantes, donaciones y una necesidad de prueba. Para volver a los datos iniciales:

```bash
docker compose down -v && docker compose up -d
```

## Limitaciones

El generador de carga, el backend y la base de datos corren en la misma máquina, así que los resultados dependen de ese equipo.

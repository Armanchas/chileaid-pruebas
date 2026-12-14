# Pruebas de carga y estrés con Grafana k6

Pruebas de rendimiento sobre el flujo de un donante en ChileAid, con [Grafana k6](https://grafana.com/oss/k6/).

## Flujo que se prueba

Cada usuario virtual repite este recorrido:

1. Se registra como donante nuevo (`POST /auth/register/donor`). Devuelve el token, así que no se usa el login, que está limitado a 5 intentos por minuto.
2. Consulta los centros (`GET /centers`) y el detalle de uno (`GET /centers/{id}`).
3. Compromete un aporte de 1 unidad (`POST /donations`).
4. Revisa sus donaciones (`GET /donations`).

Al inicio (`setup`) la cuenta de la organización crea una necesidad con una meta muy alta, para que los aportes no agoten el cupo y devuelvan 422.

## Escenarios

| Escenario | Qué hace | Duración |
|---|---|---|
| `load` | De 2 a 30 iteraciones por segundo, y baja | 7 min |
| `stress` | De 0 a 200 usuarios simultáneos, para buscar el punto de quiebre | 5 min |
| `recovery` | 5 usuarios, para comprobar que el sistema se recupera | 1 min |
| `humo` | 1 usuario, 1 iteración (solo para verificar el script) | segundos |

Criterios en `load` y `recovery`: menos de 1 % de errores y el 95 % de las respuestas en menos de 800 ms. En `stress` no hay criterio: se observa dónde se degrada.

Métricas propias: `registro_donante_duration`, `consulta_centros_duration`, `donacion_duration` y el contador `errors`.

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

Para ejecutar solo un escenario, agregar `-e ESCENARIO=load` (o `stress`, `recovery`).

## CPU y memoria

En otra terminal, antes de empezar, y detenerlo con `Ctrl+C` al terminar:

```bash
./performance/monitor-recursos.sh performance/resultados/recursos.csv
```

Registra cada pocos segundos el uso de CPU y memoria del backend y de la base de datos.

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

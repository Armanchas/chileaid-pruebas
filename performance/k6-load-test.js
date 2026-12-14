import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const ORG_EMAIL = __ENV.ORG_EMAIL || 'municipalidad.concepcion@chileaid.cl';
const SEED_PASSWORD = __ENV.SEED_PASSWORD;
const JSON_HEADERS = { 'Content-Type': 'application/json' };

const registroTrend = new Trend('registro_donante_duration');
const donacionTrend = new Trend('donacion_duration');
const centrosTrend = new Trend('consulta_centros_duration');
const errors = new Counter('errors');

const escenarios = {
  humo: {
    executor: 'per-vu-iterations',
    vus: 1,
    iterations: 1,
    exec: 'flujo',
    tags: { test_type: 'humo' },
  },
  load: {
    executor: 'ramping-arrival-rate',
    startRate: 2,
    timeUnit: '1s',
    preAllocatedVUs: 20,
    maxVUs: 100,
    stages: [
      { duration: '2m', target: 10 },
      { duration: '3m', target: 30 },
      { duration: '2m', target: 10 },
    ],
    startTime: '0s',
    exec: 'flujo',
    tags: { test_type: 'load' },
  },
  stress: {
    executor: 'ramping-vus',
    startVUs: 0,
    stages: [
      { duration: '1m', target: 20 },
      { duration: '2m', target: 100 },
      { duration: '1m', target: 200 },
      { duration: '1m', target: 0 },
    ],
    gracefulRampDown: '30s',
    startTime: '7m30s',
    exec: 'flujo',
    tags: { test_type: 'stress' },
  },
  recovery: {
    executor: 'constant-vus',
    vus: 5,
    duration: '1m',
    startTime: '14m30s',
    exec: 'flujo',
    tags: { test_type: 'recovery' },
  },
};

const elegido = __ENV.ESCENARIO;
const scenarios = elegido
  ? { [elegido]: { ...escenarios[elegido], startTime: '0s' } }
  : { load: escenarios.load, stress: escenarios.stress, recovery: escenarios.recovery };

export const options = {
  scenarios,
  thresholds: {
    'http_req_failed{test_type:load}': ['rate<0.01'],
    'http_req_duration{test_type:load}': ['p(95)<800'],
    'http_req_failed{test_type:recovery}': ['rate<0.01'],
    'http_req_duration{test_type:recovery}': ['p(95)<800'],
  },
};

function ensure(res, nombre, esperado) {
  const ok = check(res, { [nombre]: (r) => r.status === esperado });
  if (!ok) errors.add(1);
  return ok;
}

function auth(token) {
  return { headers: { ...JSON_HEADERS, Authorization: `Bearer ${token}` } };
}

export function setup() {
  if (!SEED_PASSWORD) {
    throw new Error('Falta SEED_PASSWORD (la contraseña de las cuentas del seed).');
  }
  const login = http.post(
    `${BASE_URL}/auth/login`,
    JSON.stringify({ email: ORG_EMAIL, password: SEED_PASSWORD }),
    { headers: JSON_HEADERS },
  );
  if (login.status !== 200) {
    throw new Error(`Login de la organización falló: ${login.status}`);
  }
  const orgAuth = auth(login.json('access_token'));

  const centro = http.get(`${BASE_URL}/org/center`, orgAuth).json();
  const usados = new Set((centro.necesidades || []).map((n) => n.insumo.nombre));
  const catalogo = http.get(`${BASE_URL}/org/catalog/insumos`, orgAuth).json();
  const libre = catalogo.find((i) => !usados.has(i.nombre));
  if (!libre) {
    throw new Error('No hay un insumo libre para crear la necesidad de prueba.');
  }

  const necesidad = http.post(
    `${BASE_URL}/org/needs`,
    JSON.stringify({ insumoId: libre.id, cantidadRequerida: 10000000, urgencia: 'baja' }),
    orgAuth,
  );
  if (necesidad.status !== 201) {
    throw new Error(`No se pudo crear la necesidad de prueba: ${necesidad.status}`);
  }
  return { centerId: centro.id, needId: necesidad.json('id') };
}

function registrarDonante() {
  const sufijo = `${__VU}-${Date.now()}-${Math.floor(Math.random() * 100000)}`;
  const res = http.post(
    `${BASE_URL}/auth/register/donor`,
    JSON.stringify({
      nombre: 'Carga',
      apellido: `Usuario ${sufijo}`,
      email: `carga+${sufijo}@chileaid.cl`,
      password: 'clave-carga-1',
      confirmPassword: 'clave-carga-1',
    }),
    { headers: JSON_HEADERS },
  );
  registroTrend.add(res.timings.duration);
  return ensure(res, 'donante registrado', 201) ? res.json('access_token') : null;
}

export function flujo(datos) {
  const token = registrarDonante();
  if (!token) return;

  const lista = http.get(`${BASE_URL}/centers`);
  centrosTrend.add(lista.timings.duration);
  ensure(lista, 'centros listados', 200);

  ensure(http.get(`${BASE_URL}/centers/${datos.centerId}`), 'detalle del centro', 200);

  const donacion = http.post(
    `${BASE_URL}/donations`,
    JSON.stringify({ items: [{ needId: datos.needId, cantidad: 1 }] }),
    auth(token),
  );
  donacionTrend.add(donacion.timings.duration);
  ensure(donacion, 'aporte comprometido', 201);

  ensure(http.get(`${BASE_URL}/donations`, auth(token)), 'mis donaciones', 200);

  sleep(0.5);
}

export default flujo;

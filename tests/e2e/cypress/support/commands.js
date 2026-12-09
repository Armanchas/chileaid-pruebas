// Modo evidencia: pausas visibles para que el video se pueda seguir.
const PAUSA = Number(Cypress.expose('pausa') ?? 0)

Cypress.Commands.add('pausa', (veces = 1) => {
  if (PAUSA > 0) cy.wait(PAUSA * veces, { log: false })
})

Cypress.Commands.add('paso', (numero, descripcion) => {
  cy.log(`**Paso ${numero}:** ${descripcion}`)
  cy.pausa()
})

const ROL_FRONTEND = {
  donante: 'donor',
  organizacion: 'org'
}

function correoDe(actor) {
  const correo = Cypress.expose('cuentas')[actor]
  if (!correo) throw new Error(`Actor desconocido: ${actor}`)
  return correo
}

function urlApi(ruta) {
  return `${Cypress.expose('apiUrl')}${ruta}`
}

Cypress.Commands.add('contrasenaSeed', () => {
  return cy.env(['SEED_PASSWORD']).then(({ SEED_PASSWORD }) => {
    if (!SEED_PASSWORD) {
      throw new Error('Falta SEED_PASSWORD en cypress.env.json o CYPRESS_SEED_PASSWORD')
    }
    return SEED_PASSWORD
  })
})

function login(correo, contrasena, reintentos = 1) {
  return cy
    .request({
      method: 'POST',
      url: urlApi('/auth/login'),
      body: { email: correo, password: contrasena },
      failOnStatusCode: false,
      log: false
    })
    .then(({ status, body }) => {
      if (status === 429 && reintentos > 0) {
        cy.log('Límite de login alcanzado: se espera un minuto')
        cy.wait(61000, { log: false })
        return login(correo, contrasena, reintentos - 1)
      }
      expect(status, `login de ${correo}`).to.equal(200)
      return body.access_token
    })
}

// Un login por cuenta en toda la corrida (límite de 5 por minuto en la API).
Cypress.Commands.add('tokenDe', (actor) => {
  const correo = correoDe(actor)
  return cy.task('leerToken', correo, { log: false }).then((guardado) => {
    if (guardado) return guardado
    return cy
      .contrasenaSeed()
      .then((contrasena) => login(correo, contrasena))
      .then((token) =>
        cy.task('guardarToken', { email: correo, token }, { log: false }).then(() => token)
      )
  })
})

// Deja las mismas cookies que guarda el frontend tras un login real.
Cypress.Commands.add('iniciarSesion', (actor) => {
  cy.session(
    ['sesion', actor],
    () => {
      cy.tokenDe(actor).then((token) => {
        cy.setCookie('chileaid_token', token, { log: false })
        cy.setCookie('chileaid_role', ROL_FRONTEND[actor])
      })
    },
    {
      cacheAcrossSpecs: true,
      validate() {
        cy.getCookie('chileaid_token').should('exist')
      }
    }
  )
})

// Espera a que Nuxt termine de hidratar: antes de eso los clics no responden.
Cypress.Commands.add('visitar', (ruta) => {
  cy.visit(ruta)
  cy.get('#__nuxt', { log: false }).should(($raiz) => {
    const nuxt = $raiz[0].__vue_app__?.config.globalProperties.$nuxt
    expect(nuxt?.isHydrating, 'Nuxt hidratado').to.equal(false)
  })
})

Cypress.Commands.add('api', (actor, opciones) => {
  return cy.tokenDe(actor).then((token) =>
    cy.request({
      ...opciones,
      url: urlApi(opciones.url),
      headers: { ...opciones.headers, Authorization: `Bearer ${token}` }
    })
  )
})

Cypress.Commands.add('apiPublica', (opciones) => {
  return cy.request({ ...opciones, url: urlApi(opciones.url) })
})

// Estado actual de una necesidad del centro de prueba, leído desde el backend.
Cypress.Commands.add('necesidad', (insumo) => {
  return cy.apiPublica({ url: '/centers', log: false }).then(({ body: centros }) => {
    const centro = centros.find((c) => c.nombre === Cypress.expose('centro'))
    return cy
      .apiPublica({ url: `/centers/${centro.id}/needs`, log: false })
      .then(({ body: necesidades }) => {
        const necesidad = necesidades.find((n) => n.insumo.nombre === insumo)
        if (!necesidad) {
          throw new Error(
            `La necesidad "${insumo}" no está activa. Reinicia los datos: docker compose down -v && docker compose up -d`
          )
        }
        return {
          ...necesidad,
          centroId: centro.id,
          faltan: necesidad.cantidadRequerida - necesidad.cantidadComprometida
        }
      })
  })
})

describe('E2E-10: Iniciar sesión (CU-17 / IT-17 / IT-21)', () => {
  const ESPERA_LIMITE = 61000

  /** Login por formulario; reintenta una vez si el límite de tasa está activo. */
  function loginEnFormulario(email, password) {
    cy.clearCookies()
    cy.visitar('/login')
    cy.intercept('POST', '**/auth/login').as('peticionLogin')
    cy.get('[data-cy=login-email]').clear().type(email)
    cy.get('[data-cy=login-password]').clear().type(password)
    cy.get('[data-cy=login-submit]').click()
    cy.wait('@peticionLogin').then(({ response }) => {
      if (response.statusCode !== 429) return
      cy.log('Límite de login alcanzado: se espera un minuto')
      cy.wait(ESPERA_LIMITE, { log: false, timeout: ESPERA_LIMITE + 4000 })
      cy.get('[data-cy=login-submit]').click()
      cy.wait('@peticionLogin').its('response.statusCode').should('eq', 200)
    })
  }

  /** POST /auth/login reintentando una vez si hay un 429 previo en la ventana. */
  function loginApi(body) {
    return cy
      .apiPublica({
        method: 'POST',
        url: '/auth/login',
        body,
        failOnStatusCode: false
      })
      .then((res) => {
        if (res.status !== 429) return res
        cy.log('Límite de login alcanzado: se espera un minuto')
        cy.wait(ESPERA_LIMITE, { log: false, timeout: ESPERA_LIMITE + 4000 })
        return loginApi(body)
      })
  }

  it('TC-CU17-01 autentica a los tres roles y los dirige a su panel', () => {
    cy.contrasenaSeed().then((password) => {
      const cuentas = [
        {
          rol: 'donor',
          email: Cypress.expose('cuentas').donante,
          panel: '/donor',
          titulo: 'Hola,',
          endpoint: '/donations'
        },
        {
          rol: 'org',
          email: Cypress.expose('cuentas').organizacion,
          panel: '/org',
          titulo: Cypress.expose('centro'),
          endpoint: '/org/profile'
        },
        {
          rol: 'admin',
          email: 'admin@chileaid.cl',
          panel: '/admin',
          titulo: 'Panel de administración',
          endpoint: '/admin/stats'
        }
      ]

      cuentas.forEach(({ rol, email, panel, titulo, endpoint }, indice) => {
        cy.paso(indice + 1, `Inicia sesión como ${rol} (${email})`)
        loginEnFormulario(email, password)
        cy.location('pathname').should('eq', panel)
        cy.contains('h1', titulo).should('be.visible')
        cy.getCookie('chileaid_role').its('value').should('eq', rol)
        cy.getCookie('chileaid_token').then(({ value: token }) => {
          expect(token, `token emitido para ${rol}`).to.be.a('string').and.not.be.empty
          const autorizacion = { Authorization: `Bearer ${token}` }
          cy.request({
            url: `${Cypress.expose('apiUrl')}/auth/me`,
            headers: autorizacion
          }).then(({ status, body }) => {
            expect(status).to.equal(200)
            expect(body.role).to.equal(rol)
            if (rol === 'org') {
              expect(body.organizationId, 'organizationId resuelto desde BD').to.be.a(
                'string'
              )
            } else {
              expect(body.organizationId).to.be.null
            }
          })
          cy.request({
            url: `${Cypress.expose('apiUrl')}${endpoint}`,
            headers: autorizacion
          })
            .its('status')
            .should('eq', 200)
          if (rol === 'donor') {
            cy.request({
              url: `${Cypress.expose('apiUrl')}/admin/stats`,
              headers: autorizacion,
              failOnStatusCode: false
            })
              .its('status')
              .should('eq', 403)
          }
        })
      })

      cy.paso(4, 'Un token alterado no es aceptado por /auth/me')
      cy.request({
        url: `${Cypress.expose('apiUrl')}/auth/me`,
        headers: { Authorization: 'Bearer token-invalido' },
        failOnStatusCode: false
      })
        .its('status')
        .should('eq', 401)
    })
  })

  it('TC-CU17-02 rechaza credenciales inválidas con el mismo mensaje genérico', () => {
    const emailRegistrado = Cypress.expose('cuentas').donante
    const passwordInvalida = 'xxxxxx'

    cy.paso(1, 'Caso A: email registrado con contraseña incorrecta en el formulario')
    cy.clearCookies()
    cy.visitar('/login')
    cy.intercept('POST', '**/auth/login').as('loginInvalido')
    cy.get('[data-cy=login-email]').clear().type(emailRegistrado)
    cy.get('[data-cy=login-password]').clear().type(passwordInvalida)
    cy.get('[data-cy=login-submit]').click()
    cy.wait('@loginInvalido').its('response.statusCode').should('eq', 401)
    cy.location('pathname').should('eq', '/login')
    cy.get('[role=alert]').should('have.text', 'Email o contraseña incorrectos')
    cy.getCookie('chileaid_token').should('not.exist')

    cy.paso(2, 'Caso B: email no registrado devuelve 401 idéntico (sin enumeración)')
    loginApi({ email: 'noexiste@gmail.com', password: passwordInvalida }).then(
      ({ status, body }) => {
        expect(status).to.equal(401)
        expect(body.detail).to.equal('Email o contraseña incorrectos')
      }
    )
  })

  it('TC-CU17-03 bloquea el sexto intento en el minuto y reautentica tras la ventana', () => {
    const email = Cypress.expose('cuentas').donante
    const passwordInvalida = 'xxxxxx'

    cy.paso(1, 'Asegura una ventana de límite limpia')
    cy.wait(ESPERA_LIMITE, { log: false, timeout: ESPERA_LIMITE + 4000 })

    cy.paso(2, 'Cinco intentos fallidos dentro del mismo minuto')
    for (let i = 0; i < 5; i++) {
      cy.apiPublica({
        method: 'POST',
        url: '/auth/login',
        body: { email, password: passwordInvalida },
        failOnStatusCode: false,
        log: false
      }).then(({ status, body }) => {
        expect(status, `intento ${i + 1}`).to.equal(401)
        expect(body.detail).to.equal('Email o contraseña incorrectos')
      })
    }

    cy.contrasenaSeed().then((passwordValida) => {
      cy.paso(3, 'El sexto intento con credenciales válidas se bloquea por tasa (429)')
      cy.apiPublica({
        method: 'POST',
        url: '/auth/login',
        body: { email, password: passwordValida },
        failOnStatusCode: false
      }).then(({ status, body }) => {
        expect(status).to.equal(429)
        expect(body.error).to.include('Rate limit exceeded: 5 per 1 minute')
      })

      cy.paso(4, 'El formulario muestra el aviso y no emite token')
      cy.clearCookies()
      cy.visitar('/login')
      cy.intercept('POST', '**/auth/login').as('loginBloqueado')
      cy.get('[data-cy=login-email]').clear().type(email)
      cy.get('[data-cy=login-password]').clear().type(passwordValida)
      cy.get('[data-cy=login-submit]').click()
      cy.wait('@loginBloqueado').its('response.statusCode').should('eq', 429)
      cy.get('[role=alert]').should('contain.text', 'No se pudo iniciar sesión')
      cy.getCookie('chileaid_token').should('not.exist')

      cy.paso(5, 'Pasada la ventana, las credenciales válidas vuelven a funcionar')
      cy.wait(ESPERA_LIMITE, { log: false, timeout: ESPERA_LIMITE + 4000 })
      loginEnFormulario(email, passwordValida)
      cy.location('pathname').should('eq', '/donor')
      cy.getCookie('chileaid_token').should('exist')
      cy.getCookie('chileaid_role').its('value').should('eq', 'donor')
    })
  })
})

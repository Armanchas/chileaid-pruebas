describe('E2E-8: Donante hace seguimiento de sus aportes (CU-06)', () => {
  const codigosVisibles = () =>
    cy.get('[data-cy=donacion] [data-cy=codigo-donacion]').then(($codigos) =>
      $codigos.toArray().map((el) => el.textContent.trim())
    )

  it('TC-CU06-01 consulta datos, QR y cambio de estado de un aporte', () => {
    const CANTIDAD = 2

    cy.necesidad('Pañales').then((necesidad) => {
      expect(necesidad.faltan, 'precondición: necesidad con cupo').to.be.at.least(CANTIDAD)
      cy.api('donante', {
        method: 'POST',
        url: '/donations',
        body: { items: [{ needId: necesidad.id, cantidad: CANTIDAD }] }
      }).then(({ status, body }) => {
        expect(status, 'precondición: aporte creado').to.equal(201)
        cy.wrap(body.codigoSeguimiento).as('codigo')
        cy.wrap(necesidad.insumo.unidad).as('unidad')
      })
    })

    cy.paso(1, 'Accede al historial desde su perfil')
    cy.iniciarSesion('donante')
    cy.visitar('/donor/profile')
    cy.contains('button', 'Ver historial →').click()
    cy.location('pathname').should('eq', '/donor/tracking')

    cy.paso(2, 'Ve el aporte pendiente con código, centro, insumos, fecha y estado')
    cy.get('@codigo').then((codigo) => {
      cy.contains('[data-cy=donacion]', codigo).as('tarjeta')
    })
    cy.get('@tarjeta')
      .find('[data-cy=estado-donacion]')
      .should('have.text', 'Pendiente de entrega')
    cy.get('@unidad').then((unidad) => {
      cy.get('@tarjeta')
        .should('contain.text', Cypress.expose('centro'))
        .and('contain.text', `${CANTIDAD} ${unidad} de Pañales`)
    })
    cy.get('@codigo').then((codigo) => {
      cy.api('donante', { url: '/donations?limit=10&offset=0' }).then(({ body }) => {
        const donacion = body.items.find((d) => d.codigoSeguimiento === codigo)
        expect(donacion).to.exist
        cy.get('@tarjeta').should('contain.text', donacion.createdAt.slice(0, 10))
        codigosVisibles().then((visibles) => {
          expect(visibles, 'orden más reciente primero').to.deep.equal(
            body.items.map((d) => d.codigoSeguimiento)
          )
        })
      })
    })

    cy.paso(3, 'Abre el QR del aporte')
    cy.get('@codigo').then((codigo) => {
      cy.get('@tarjeta').contains('button', 'Ver QR').click()
      cy.contains('h3', 'Código QR').should('be.visible')
      cy.contains('p', codigo).should('be.visible')
      cy.get('.fixed.inset-0').contains('button', 'Cerrar').click()
      cy.contains('h3', 'Código QR').should('not.exist')
    })

    cy.paso(4, 'La organización confirma la recepción y el estado se actualiza')
    cy.get('@codigo').then((codigo) => {
      cy.api('organizacion', {
        method: 'POST',
        url: '/org/receptions/confirm',
        body: { codigo }
      }).its('status').should('eq', 200)
      cy.visitar('/donor/tracking')
      cy.contains('[data-cy=donacion]', codigo).as('tarjetaRecibida')
      cy.get('@tarjetaRecibida')
        .find('[data-cy=estado-donacion]')
        .should('have.text', 'Recibido por el centro ✓')
      cy.get('@tarjetaRecibida').should('contain.text', 'Gracias por tu aporte')
      cy.get('@tarjetaRecibida').find('[data-cy=cancelar-donacion]').should('not.exist')
    })
  })

  it('TC-CU06-02 muestra el estado vacío para un donante sin aportes', () => {
    const correo = `seguimiento.vacio.${Date.now()}@chileaid.cl`
    cy.apiPublica({
      method: 'POST',
      url: '/auth/register/donor',
      body: {
        nombre: 'Sin',
        apellido: 'Aportes',
        email: correo,
        password: 'clave-e2e-123',
        confirmPassword: 'clave-e2e-123'
      }
    }).then(({ status, body }) => {
      expect(status, 'precondición: donante nuevo registrado').to.equal(201)
      cy.setCookie('chileaid_token', body.access_token, { log: false })
      cy.setCookie('chileaid_role', 'donor', { log: false })
      cy.wrap(body.access_token).as('tokenNuevo')
    })

    cy.paso(1, 'Accede al historial sin aportes registrados')
    cy.visitar('/donor/tracking')
    cy.contains('h1', 'Mis donaciones').should('be.visible')
    cy.contains('0 donaciones registradas').should('be.visible')
    cy.contains('Aún no has realizado ninguna donación.').should('be.visible')
    cy.get('[data-cy=donacion]').should('not.exist')

    cy.paso(2, 'El backend confirma el listado vacío')
    cy.get('@tokenNuevo').then((token) => {
      cy.request({
        url: `${Cypress.expose('apiUrl')}/donations`,
        headers: { Authorization: `Bearer ${token}` }
      }).then(({ status, body }) => {
        expect(status).to.equal(200)
        expect(body.total).to.equal(0)
        expect(body.items).to.deep.equal([])
      })
    })
  })

  it('TC-CU06-03 pagina el historial de más reciente a más antiguo', () => {
    const CANTIDAD_APORTES = 11

    cy.necesidad('Pañales').then((necesidad) => {
      expect(necesidad.faltan, 'precondición: cupo para 11 aportes').to.be.at.least(
        CANTIDAD_APORTES
      )
      for (let i = 0; i < CANTIDAD_APORTES; i++) {
        cy.api('donante', {
          method: 'POST',
          url: '/donations',
          body: { items: [{ needId: necesidad.id, cantidad: 1 }] },
          log: false
        }).its('status').should('eq', 201)
      }
    })

    cy.paso(1, 'Abre el historial con más de 10 aportes')
    cy.iniciarSesion('donante')
    cy.visitar('/donor/tracking')
    cy.api('donante', { url: '/donations?limit=10&offset=0' }).as('pagina1Api')
    cy.get('@pagina1Api').then(({ body }) => {
      expect(body.total).to.be.at.least(CANTIDAD_APORTES)
      cy.get('[data-cy=donacion]').should('have.length', 10)
      codigosVisibles().should('deep.equal', body.items.map((d) => d.codigoSeguimiento))
    })
    cy.contains('Página 1 de').should('be.visible')

    cy.paso(2, 'Avanza a la página 2')
    cy.intercept('GET', '**/donations?*offset=10*').as('pagina2')
    cy.contains('button', 'Siguiente →').click()
    cy.wait('@pagina2').its('response.statusCode').should('eq', 200)
    cy.contains('Página 2 de').should('be.visible')
    cy.api('donante', { url: '/donations?limit=10&offset=10' }).then(({ body }) => {
      expect(body.items.length).to.be.greaterThan(0)
      cy.get('[data-cy=donacion] [data-cy=codigo-donacion]')
        .first()
        .should('have.text', body.items[0].codigoSeguimiento)
    })

    cy.paso(3, 'Regresa a la página 1')
    cy.contains('button', '← Anterior').click()
    cy.contains('Página 1 de').should('be.visible')
    cy.get('@pagina1Api').then(({ body }) => {
      cy.get('[data-cy=donacion] [data-cy=codigo-donacion]')
        .first()
        .should('have.text', body.items[0].codigoSeguimiento)
    })
  })
})

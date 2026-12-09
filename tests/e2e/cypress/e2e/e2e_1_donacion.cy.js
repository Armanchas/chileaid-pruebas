describe('E2E-1: Donante compromete un aporte y lo ve en su seguimiento', () => {
  const INSUMO = 'Pañales'
  const CANTIDAD = 2

  beforeEach(() => {
    cy.necesidad(INSUMO)
      .as('antes')
      .then((necesidad) => {
        expect(necesidad.estado, 'precondición: necesidad activa').to.equal('activa')
        expect(necesidad.faltan, 'precondición: necesidad con cupo').to.be.at.least(CANTIDAD)
      })
  })

  it('registra el aporte pendiente con su código de seguimiento', function () {
    cy.paso(1, 'Inicia sesión desde el formulario')
    cy.visitar('/login')
    cy.get('[data-cy=login-email]').type(Cypress.expose('cuentas').donante)
    cy.contrasenaSeed().then((contrasena) => {
      cy.get('[data-cy=login-password]').type(contrasena, { log: false })
    })
    cy.get('[data-cy=login-submit]').click()
    cy.location('pathname').should('eq', '/donor')

    cy.paso(2, 'Abre el centro y el formulario de donación')
    cy.get('nav[aria-label="Navegación principal de donante"]').contains('Centros').click()
    cy.contains('[data-cy=centro-card]', Cypress.expose('centro')).find('[data-cy=ver-centro]').click()
    cy.get('[data-cy=donar-centro]').click()

    cy.paso(3, `Compromete ${CANTIDAD} paquetes de ${INSUMO}`)
    cy.intercept('POST', '**/donations').as('crearDonacion')
    cy.get(`[data-cy=cantidad-${this.antes.id}]`).type(String(CANTIDAD))
    cy.contains(`${CANTIDAD} paquetes de ${INSUMO}`).should('be.visible')
    cy.pausa()
    cy.get('[data-cy=confirmar-donacion]').click()
    cy.wait('@crearDonacion').its('response.statusCode').should('eq', 201)

    cy.paso(4, 'Recibe el código de seguimiento')
    cy.contains('¡Donación comprometida!').should('be.visible')
    cy.get('[data-cy=codigo-seguimiento]')
      .invoke('text')
      .then((texto) => texto.trim())
      .should('match', /^CA-[0-9A-F]{8}$/i)
      .as('codigo')

    cy.paso(5, 'Ve el aporte pendiente en su seguimiento')
    cy.get('[data-cy=ver-donaciones]').click()
    cy.location('pathname').should('eq', '/donor/tracking')
    cy.get('@codigo').then((codigo) => {
      cy.contains('[data-cy=donacion]', codigo)
        .find('[data-cy=estado-donacion]')
        .should('have.text', 'Pendiente de entrega')
    })

    cy.paso(6, 'El backend registró el aporte')
    cy.get('@codigo').then((codigo) => {
      cy.api('donante', { url: '/donations' }).then(({ body }) => {
        const donacion = body.items.find((d) => d.codigoSeguimiento === codigo)
        expect(donacion.estado).to.equal('pendiente')
        expect(donacion.items[0].insumoNombre).to.equal(INSUMO)
        expect(donacion.items[0].cantidad).to.equal(CANTIDAD)
      })
    })
    cy.necesidad(INSUMO)
      .its('cantidadComprometida')
      .should('eq', this.antes.cantidadComprometida + CANTIDAD)
  })
})

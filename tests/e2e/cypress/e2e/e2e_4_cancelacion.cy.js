describe('E2E-4: Aporte que completa la meta y luego se cancela', () => {
  const INSUMO = 'Calzado'

  const necesidadSegunOrganizacion = (id) =>
    cy
      .api('organizacion', { url: '/org/needs' })
      .then(({ body }) => body.find((n) => n.id === id))

  beforeEach(() => {
    cy.necesidad(INSUMO)
      .as('antes')
      .then((necesidad) => {
        expect(necesidad.estado, 'precondición: necesidad activa').to.equal('activa')
        expect(necesidad.faltan, 'precondición: necesidad con cupo').to.be.greaterThan(0)
      })
  })

  it('completa la necesidad y al cancelar la reabre con el cupo liberado', function () {
    cy.paso(1, 'Abre el formulario de donación')
    cy.iniciarSesion('donante')
    cy.visitar(`/donor/donate/${this.antes.centroId}`)
    cy.contains(`Faltan ${this.antes.faltan}`).should('be.visible')

    cy.paso(2, `Dona exactamente lo que falta: ${this.antes.faltan}`)
    cy.intercept('POST', '**/donations').as('crearDonacion')
    cy.get(`[data-cy=cantidad-${this.antes.id}]`).type(String(this.antes.faltan))
    cy.pausa()
    cy.get('[data-cy=confirmar-donacion]').click()
    cy.wait('@crearDonacion').its('response.statusCode').should('eq', 201)
    cy.contains('¡Donación comprometida!').should('be.visible')
    cy.get('[data-cy=codigo-seguimiento]')
      .invoke('text')
      .then((texto) => texto.trim())
      .as('codigo')

    cy.paso(3, 'La necesidad queda completada al 100%')
    necesidadSegunOrganizacion(this.antes.id).then((necesidad) => {
      expect(necesidad.estado).to.equal('completada')
      expect(necesidad.cobertura).to.equal(100)
    })

    cy.paso(4, 'Cancela el aporte desde su seguimiento')
    cy.get('[data-cy=ver-donaciones]').click()
    cy.location('pathname').should('eq', '/donor/tracking')
    cy.on('window:confirm', (mensaje) => {
      expect(mensaje).to.contain('cancelar esta donación')
      return true
    })
    cy.intercept('POST', '**/donations/*/cancel').as('cancelar')
    cy.get('@codigo').then((codigo) => {
      cy.contains('[data-cy=donacion]', codigo).as('tarjeta')
    })
    cy.get('@tarjeta').find('[data-cy=cancelar-donacion]').click()
    cy.wait('@cancelar').its('response.statusCode').should('eq', 200)

    cy.paso(5, 'Ve el aporte cancelado')
    cy.get('@tarjeta').find('[data-cy=estado-donacion]').should('have.text', 'Cancelada')
    cy.get('@tarjeta').should('contain.text', 'Cancelado por ti')
    cy.get('@tarjeta').scrollIntoView({ offset: { top: -150, left: 0 } })

    cy.paso(6, 'El backend reabrió la necesidad con el cupo liberado')
    cy.get('@codigo').then((codigo) => {
      cy.api('donante', { url: '/donations' }).then(({ body }) => {
        const donacion = body.items.find((d) => d.codigoSeguimiento === codigo)
        expect(donacion.estado).to.equal('cancelada')
      })
    })
    necesidadSegunOrganizacion(this.antes.id).then((necesidad) => {
      expect(necesidad.estado).to.equal('activa')
      expect(necesidad.cantidadComprometida).to.equal(this.antes.cantidadComprometida)
    })
  })
})

describe('E2E-3: Aporte que supera lo que falta es rechazado', () => {
  const INSUMO = 'Bidones de agua'

  beforeEach(() => {
    cy.necesidad(INSUMO)
      .as('antes')
      .then((necesidad) => {
        expect(necesidad.estado, 'precondición: necesidad activa').to.equal('activa')
      })
    cy.api('donante', { url: '/donations' }).its('body.total').as('aportesAntes')
  })

  it('muestra un error y no registra el aporte', function () {
    const exceso = this.antes.faltan + 1

    cy.paso(1, 'Abre el formulario de donación')
    cy.iniciarSesion('donante')
    cy.visitar(`/donor/donate/${this.antes.centroId}`)
    cy.contains(`Faltan ${this.antes.faltan}`).should('be.visible')

    cy.paso(2, 'Sin cantidades, no puede confirmar')
    cy.get('[data-cy=confirmar-donacion]').should('be.disabled')

    cy.paso(3, `Intenta donar ${exceso}, uno más de lo que falta`)
    cy.intercept('POST', '**/donations').as('crearDonacion')
    cy.get(`[data-cy=cantidad-${this.antes.id}]`).type(String(exceso))
    cy.pausa()
    cy.get('[data-cy=confirmar-donacion]').click()
    cy.wait('@crearDonacion').its('response.statusCode').should('eq', 422)

    cy.paso(4, 'Ve un mensaje de error y ningún código')
    cy.get('[data-cy=error-donacion]')
      .should('be.visible')
      .and('contain.text', 'supera lo que falta')
    cy.get('[data-cy=codigo-seguimiento]').should('not.exist')
    cy.location('pathname').should('eq', `/donor/donate/${this.antes.centroId}`)

    cy.paso(5, 'El backend no registró ningún aporte')
    cy.api('donante', { url: '/donations' }).its('body.total').should('eq', this.aportesAntes)
    cy.necesidad(INSUMO)
      .its('cantidadComprometida')
      .should('eq', this.antes.cantidadComprometida)
  })
})

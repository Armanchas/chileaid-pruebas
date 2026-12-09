describe('E2E-2: Organización confirma la recepción con el código de seguimiento', () => {
  const INSUMO = 'Pañales'
  const CANTIDAD = 3

  beforeEach(() => {
    cy.necesidad(INSUMO)
      .as('antes')
      .then((necesidad) => {
        expect(necesidad.faltan, 'precondición: necesidad con cupo').to.be.at.least(CANTIDAD)

        cy.api('donante', {
          method: 'POST',
          url: '/donations',
          body: { items: [{ needId: necesidad.id, cantidad: CANTIDAD }] }
        }).then(({ status, body }) => {
          expect(status, 'precondición: aporte pendiente creado').to.equal(201)
          cy.wrap(body.codigoSeguimiento).as('codigo')
        })
      })
  })

  it('confirma el aporte y lo incorpora al inventario del centro', function () {
    cy.paso(1, 'Abre Recepciones y ve el aporte pendiente')
    cy.iniciarSesion('organizacion')
    cy.visitar('/org/receptions')
    cy.contains('[data-cy=recepcion-pendiente]', this.codigo).should('be.visible')

    cy.paso(2, `Confirma la recepción con el código ${this.codigo}`)
    cy.intercept('POST', '**/org/receptions/confirm').as('confirmar')
    cy.get('[data-cy=codigo-recepcion]').type(this.codigo)
    cy.pausa()
    cy.get('[data-cy=confirmar-recepcion]').click()
    cy.wait('@confirmar').its('response.statusCode').should('eq', 200)

    cy.paso(3, 'Ve la confirmación y el aporte sale de pendientes')
    cy.get('[data-cy=recepcion-confirmada]').should('contain.text', `Recepción ${this.codigo} confirmada`)
    cy.contains('[data-cy=recepcion-pendiente]', this.codigo).should('not.exist')

    cy.paso(4, 'El backend registró la recepción y el inventario')
    cy.api('donante', { url: '/donations' }).then(({ body }) => {
      const donacion = body.items.find((d) => d.codigoSeguimiento === this.codigo)
      expect(donacion.estado).to.equal('recibido')
      expect(donacion.confirmadoAt).to.not.be.null
    })
    cy.necesidad(INSUMO)
      .its('cantidadRecibida')
      .should('eq', this.antes.cantidadRecibida + CANTIDAD)
    cy.api('organizacion', { url: '/org/stock' }).then(({ body }) => {
      const stock = body.find((item) => item.insumoNombre === INSUMO)
      expect(stock, `${INSUMO} en el inventario`).to.exist
      expect(stock.cantidadDisponible).to.be.at.least(CANTIDAD)
    })
  })
})

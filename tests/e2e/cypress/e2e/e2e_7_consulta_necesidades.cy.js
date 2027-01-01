describe('E2E-7: Donante consulta centros y sus necesidades (CU-04)', () => {
  const etiquetaEstado = {
    en_capacidad: 'En capacidad',
    critico: 'Crítico',
    cerrado: 'Cerrado'
  }

  const selectorRegion = () =>
    cy.contains('label', 'Región').parent().find('select')

  beforeEach(() => {
    cy.apiPublica({ url: '/centers' }).then(({ body: centros }) => {
      cy.wrap(centros).as('centrosApi')
      const centro = centros.find((c) => c.nombre === Cypress.expose('centro'))
      expect(centro, 'precondición: centro del seed en el listado').to.exist
      cy.wrap(centro).as('centroApi')
      return cy.apiPublica({ url: `/centers/${centro.id}` })
    }).then(({ body: detalle }) => {
      cy.wrap(detalle).as('detalleApi')
    })
  })

  it('TC-CU04-01 filtra por región y consulta el detalle con sus necesidades activas', function () {
    cy.paso(1, 'Accede al listado de centros como donante')
    cy.iniciarSesion('donante')
    cy.visitar('/donor/centers')

    cy.contains('[data-cy=centro-card]', this.centroApi.nombre).as('tarjeta')
    cy.get('@tarjeta')
      .should('contain.text', `Cobertura ${this.centroApi.cobertura}%`)
      .and('contain.text', etiquetaEstado[this.centroApi.estado])

    cy.paso(2, `Filtra el listado por la región "${this.centroApi.region}"`)
    selectorRegion().select(this.centroApi.region)
    const visibles = this.centrosApi.filter((c) => c.region === this.centroApi.region)
    const ocultos = this.centrosApi.filter((c) => c.region !== this.centroApi.region)
    cy.get('[data-cy=centro-card]').should('have.length', visibles.length)
    visibles.forEach((c) => {
      cy.contains('[data-cy=centro-card]', c.nombre).should('be.visible')
    })
    ocultos.forEach((c) => {
      cy.contains('[data-cy=centro-card]', c.nombre).should('not.exist')
    })

    cy.paso(3, 'Abre el detalle del centro')
    cy.get('@tarjeta').find('[data-cy=ver-centro]').click()
    cy.location('pathname').should('eq', `/donor/center/${this.centroApi.id}`)

    cy.paso(4, 'Consulta dirección, horario, contacto y cobertura')
    cy.contains('h1', this.centroApi.nombre)
      .closest('header')
      .should('contain.text', this.detalleApi.direccion)
      .and('contain.text', this.detalleApi.horario)
      .and('contain.text', `Cobertura general ${this.detalleApi.cobertura}%`)
    cy.contains('h3', 'Información de contacto')
      .parent()
      .should('contain.text', this.detalleApi.coordinador)
      .and('contain.text', this.detalleApi.telefono)

    cy.paso(5, 'Verifica cantidad, urgencia y cobertura de las necesidades activas')
    const activas = this.detalleApi.necesidades.filter((n) => n.estado !== 'completada')
    expect(activas, 'precondición: necesidades activas').to.have.length.greaterThan(0)
    activas.forEach((n) => {
      if (n.urgencia === 'alta') {
        cy.contains('h2', 'Necesidades Urgentes')
          .closest('section')
          .should('contain.text', n.insumo.nombre)
          .and('contain.text', `Requeridos: ${n.cantidadRequerida} ${n.insumo.unidad}`)
          .and('contain.text', `Cobertura ${n.cobertura}%`)
      } else {
        cy.contains('h2', 'Otras Necesidades')
          .closest('section')
          .should('contain.text', n.insumo.nombre)
          .and('contain.text', `${n.cantidadRequerida} ${n.insumo.unidad}`)
          .and('contain.text', `Cubierto ${n.cobertura}%`)
      }
    })
  })

  it('TC-CU04-02 informa que el centro inexistente no fue encontrado', () => {
    const idInexistente = '00000000-0000-4000-8000-000000000000'

    cy.paso(1, 'Comprueba que la API responde 404 para un UUID inexistente')
    cy.apiPublica({ url: `/centers/${idInexistente}`, failOnStatusCode: false })
      .its('status')
      .should('eq', 404)

    cy.paso(2, 'Abre directamente la URL de detalle del centro inexistente')
    cy.iniciarSesion('donante')
    cy.visit(`/donor/center/${idInexistente}`, { failOnStatusCode: false })
    cy.get('#__nuxt', { log: false }).should(($raiz) => {
      const nuxt = $raiz[0].__vue_app__?.config.globalProperties.$nuxt
      expect(nuxt?.isHydrating, 'Nuxt hidratado').to.equal(false)
    })

    cy.paso(3, 'Ve el aviso y puede regresar al listado sin quedar en error')
    cy.get('[role=alert]').should('contain.text', '404 Not Found')
    cy.contains('h1', 'Centros de acopio').should('not.exist')
    cy.get('nav[aria-label="Navegación principal de donante"]').contains('Centros').click()
    cy.location('pathname').should('eq', '/donor/centers')
    cy.contains('[data-cy=centro-card]', Cypress.expose('centro')).should('be.visible')
  })

  it('TC-CU04-03 muestra el estado vacío cuando los filtros no tienen coincidencias', () => {
    cy.paso(1, 'Abre el listado de centros')
    cy.iniciarSesion('donante')
    cy.visitar('/donor/centers')

    cy.paso(2, 'Aplica una región sin centros y un tipo de emergencia')
    selectorRegion().select('Arica y Parinacota')
    cy.contains('button', 'Incendio').click()
    cy.contains('Mostrando 0 centros').should('be.visible')
    cy.contains('No hay centros que coincidan con los filtros seleccionados').should('be.visible')
    cy.get('[data-cy=centro-card]').should('not.exist')

    cy.paso(3, 'El backend devuelve 200 con lista vacía')
    cy.apiPublica({ url: '/centers', qs: { region: 'Arica y Parinacota' } })
      .then(({ status, body }) => {
        expect(status).to.equal(200)
        expect(body).to.deep.equal([])
      })

    cy.paso(4, 'Limpiar filtros restaura el listado')
    cy.contains('button', 'Limpiar filtros').click()
    cy.contains('[data-cy=centro-card]', Cypress.expose('centro')).should('be.visible')
  })
})

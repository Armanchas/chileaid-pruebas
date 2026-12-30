describe('E2E-5: Donante nuevo se registra, edita perfil, ubica centros y los ve en el mapa', () => {
  const esperarHidratacion = () => {
    cy.get('#__nuxt', { log: false }).should(($raiz) => {
      const nuxt = $raiz[0].__vue_app__?.config.globalProperties.$nuxt
      expect(nuxt?.isHydrating, 'Nuxt hidratado').to.equal(false)
    })
  }

  it('completa el recorrido de registro, perfil, centros y mapa', () => {
    const sufijo = `${Date.now()}-${Math.floor(Math.random() * 1000)}`
    const correo = `nuevo.donante.${sufijo}@chileaid.cl`

    cy.paso(1, 'Se registra como donante nuevo (CU-16)')
    cy.intercept('POST', '**/auth/register/donor').as('registroDonante')
    cy.visitar('/register/donor')
    cy.get('#register-nombre').type('Lucía')
    cy.get('#register-apellido').type('Valdés')
    cy.get('#register-email').type(correo)
    cy.get('#register-password').type('clave-e2e-123')
    cy.get('#register-confirm-password').type('clave-e2e-123')
    cy.get('button[type="submit"]').click()

    cy.wait('@registroDonante').its('response.statusCode').should('eq', 201)
    cy.location('pathname').should('eq', '/donor')

    cy.paso(2, 'Consulta y actualiza su perfil (CU-09)')
    cy.get('nav[aria-label="Navegación principal de donante"]').contains('Perfil').click()
    cy.location('pathname').should('eq', '/donor/profile')
    esperarHidratacion()

    cy.intercept('PUT', '**/me/donor').as('actualizarPerfil')
    cy.get('#profile-nombre').clear().type('Lucía Paz')
    cy.contains('button', 'Guardar cambios').click()
    cy.wait('@actualizarPerfil').its('response.statusCode').should('eq', 200)
    cy.contains('✓ Cambios guardados').should('be.visible')

    cy.reload()
    esperarHidratacion()
    cy.get('#profile-nombre').should('have.value', 'Lucía Paz')

    cy.paso(3, 'Ubica centros cercanos y filtra el listado (CU-10)')
    cy.get('nav[aria-label="Navegación principal de donante"]').contains('Centros').click()
    cy.location('pathname').should('eq', '/donor/centers')
    esperarHidratacion()

    cy.contains('[data-cy=centro-card]', Cypress.expose('centro')).should('be.visible')
    cy.contains('button', 'Incendio').click()
    cy.contains('[data-cy=centro-card]', 'Centro de Acopio Bomberos Los Ángeles').should('be.visible')
    cy.contains('[data-cy=centro-card]', Cypress.expose('centro')).should('not.exist')
    cy.contains('button', 'Limpiar filtros').click()
    cy.contains('[data-cy=centro-card]', Cypress.expose('centro')).should('be.visible')

    cy.paso(4, 'Visualiza los centros en el mapa interactivo (CU-11)')
    cy.get('nav[aria-label="Navegación principal de donante"]').contains('Mapa').click()
    cy.location('pathname').should('eq', '/donor/map')
    esperarHidratacion()

    cy.get('#map .leaflet-marker-icon').should('have.length.at.least', 1)
    cy.get('#map .leaflet-marker-icon').first().click({ force: true })
    cy.get('aside').should('be.visible')
    cy.get('aside').contains('button', 'Ver detalle completo').click()
    cy.location('pathname').should('match', /^\/donor\/center\//)
  })
})

function valorMetrica(etiqueta) {
  return cy.contains('p', etiqueta).parent().find('span').first()
}

describe('E2E-11: Administración de la plataforma (CU-12, CU-13 y CU-19)', () => {
  it('gestiona el catálogo y las emergencias y lo refleja en las métricas', () => {
    const id = `${Date.now()}-${Cypress._.random(1000, 9999)}`
    const insumo = `Kit E2E ${id}`
    const emergencia = `Incendio E2E ${id}`
    let tokenAdmin
    let inicial

    const apiAdmin = (opciones) =>
      cy.apiPublica({ ...opciones, headers: { Authorization: `Bearer ${tokenAdmin}` } })

    cy.paso(1, 'El administrador inicia sesión y ve las métricas globales')
    cy.intercept('POST', '**/auth/login').as('login')
    cy.intercept('GET', '**/admin/stats*').as('metricas')
    cy.intercept('GET', '**/admin/activity*').as('actividad')
    cy.visitar('/login')
    cy.get('[data-cy=login-email]').type(Cypress.expose('adminEmail') ?? 'admin@chileaid.cl')
    cy.contrasenaSeed().then((password) => {
      cy.get('[data-cy=login-password]').type(password, { log: false })
    })
    cy.get('[data-cy=login-submit]').click()
    cy.wait('@login').then(({ response }) => {
      expect(response.statusCode).to.equal(200)
      tokenAdmin = response.body.access_token
    })
    cy.location('pathname').should('eq', '/admin')
    cy.wait('@actividad').its('response.statusCode').should('eq', 200)
    cy.wait('@metricas').then(({ response }) => {
      expect(response.statusCode).to.equal(200)
      inicial = response.body
      valorMetrica('Emergencias activas').should('have.text', String(inicial.emergenciasActivas))
      valorMetrica('Centros operativos').should('have.text', String(inicial.centrosOperativos))
      valorMetrica('Donaciones totales').should('have.text', String(inicial.donacionesTotales))
    })
    cy.contains('h2', 'Actividad reciente').should('be.visible')

    cy.paso(2, 'Agrega un insumo al catálogo')
    cy.contains('button', 'Gestionar catálogo de insumos').click()
    cy.location('pathname').should('eq', '/admin/catalog')
    cy.contains('button', 'Agregar insumo').click()
    cy.get('#admin-insumo-nombre').type(insumo)
    cy.get('#admin-insumo-categoria').select('higiene')
    cy.get('#admin-insumo-unidad').select('unidades')
    cy.intercept('POST', '**/admin/catalog').as('crearInsumo')
    cy.contains('button', 'Agregar al catálogo').click()
    cy.wait('@crearInsumo').its('response.statusCode').should('eq', 201)
    cy.contains('td', insumo).should('be.visible')
    cy.then(() => apiAdmin({ url: '/admin/catalog' }))
      .its('body')
      .should((catalogo) => {
        expect(catalogo.map((i) => i.nombre)).to.include(insumo)
      })

    cy.paso(3, 'Un insumo con el mismo nombre en mayúsculas se rechaza')
    cy.contains('button', 'Agregar insumo').click()
    cy.get('#admin-insumo-nombre').type(insumo.toUpperCase())
    cy.get('#admin-insumo-categoria').select('higiene')
    cy.get('#admin-insumo-unidad').select('unidades')
    cy.contains('button', 'Agregar al catálogo').click()
    cy.wait('@crearInsumo').its('response.statusCode').should('eq', 409)
    cy.contains('Ya existe un insumo con ese nombre').should('be.visible')
    cy.contains('button', 'Cancelar').click()

    cy.paso(4, 'Crea una emergencia y queda visible para el público')
    cy.visitar('/admin/emergencies')
    cy.contains('button', 'Nueva emergencia').click()
    cy.get('#admin-emergency-nombre').type(emergencia)
    cy.get('#admin-emergency-tipo').select('incendio')
    cy.get('#admin-emergency-zona').type('Biobío')
    cy.get('#admin-emergency-fecha').type('2026-12-30')
    cy.intercept('POST', '**/admin/emergencies').as('crearEmergencia')
    cy.contains('button', 'Crear emergencia').click()
    cy.wait('@crearEmergencia').its('response.statusCode').should('eq', 201)
    cy.contains('li', emergencia).should('contain', 'Activa')
    cy.apiPublica({ url: '/emergencies' })
      .its('body')
      .should((activas) => {
        expect(activas.map((e) => e.nombre)).to.include(emergencia)
      })

    cy.paso(5, 'Las métricas del panel suman la nueva emergencia')
    cy.visitar('/admin')
    cy.then(() => {
      valorMetrica('Emergencias activas').should('have.text', String(inicial.emergenciasActivas + 1))
    })

    cy.paso(6, 'Cierra la emergencia y da de baja el insumo')
    cy.on('window:confirm', () => true)
    cy.visitar('/admin/emergencies')
    cy.intercept('POST', '**/admin/emergencies/*/close').as('cerrarEmergencia')
    cy.contains('li', emergencia).contains('button', 'Cerrar emergencia').click()
    cy.wait('@cerrarEmergencia').its('response.statusCode').should('eq', 200)
    cy.contains('li', emergencia).should('contain', 'Cerrada')
    cy.apiPublica({ url: '/emergencies' })
      .its('body')
      .should((activas) => {
        expect(activas.map((e) => e.nombre)).not.to.include(emergencia)
      })

    cy.visitar('/admin/catalog')
    cy.intercept('DELETE', '**/admin/catalog/*').as('eliminarInsumo')
    cy.contains('tr', insumo).contains('button', 'Eliminar').click()
    cy.wait('@eliminarInsumo').its('response.statusCode').should('eq', 200)
    cy.contains('td', insumo).should('not.exist')

    cy.paso(7, 'El panel vuelve al número inicial de emergencias activas')
    cy.visitar('/admin')
    cy.then(() => {
      valorMetrica('Emergencias activas').should('have.text', String(inicial.emergenciasActivas))
    })
  })
})

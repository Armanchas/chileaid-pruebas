describe('E2E-6: Alta y aprobación de una organización (CU-01, CU-02 y CU-14)', () => {
  it('adjunta acreditación y queda habilitada después de la aprobación', () => {
    const id = `${Date.now()}-${Cypress._.random(1000, 9999)}`
    const nombre = `Fundación E2E ${id}`
    const email = `org-${id}@prueba.cl`
    const archivo = 'acreditacion.pdf'
    let tokenOrg
    let orgId

    cy.paso(1, 'Completa el registro con un documento de respaldo')
    cy.visitar('/register/org')
    cy.get('#org-nombre').type(nombre)
    cy.get('#org-tipo-centro').select('centro_acopio')
    cy.get('#org-region').select('Biobío')
    cy.get('#org-direccion').type('Prat 100, Concepción')
    cy.get('#org-contacto').type('Ana Pérez')
    cy.get('#org-email').type(email)
    cy.get('#org-telefono').type('+56912345678')
    cy.contrasenaSeed().then((password) => {
      cy.get('#org-password').type(password, { log: false })
      cy.get('#org-confirm-password').type(password, { log: false })
    })
    cy.get('#org-documento').selectFile({
      contents: Cypress.Buffer.from('%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n'),
      fileName: archivo,
      mimeType: 'application/pdf'
    })
    cy.intercept('POST', '**/auth/register/org').as('registrarOrg')
    cy.intercept('POST', '**/auth/login').as('loginRegistro')
    cy.intercept('POST', '**/org/documents').as('guardarDocumento')
    cy.contains('button', 'Solicitar verificación').should('be.enabled').click()
    cy.wait('@registrarOrg').its('response.statusCode').should('eq', 201)
    cy.wait('@loginRegistro').then(({ response }) => {
      expect(response.statusCode).to.equal(200)
      tokenOrg = response.body.access_token
    })
    cy.wait('@guardarDocumento').its('response.statusCode').should('eq', 201)
    cy.location('pathname').should('eq', '/login')
    cy.location('search').should('not.contain', 'docPending')
    cy.getCookie('chileaid_token').should('not.exist')

    cy.paso(2, 'La organización pendiente aún no puede operar')
    cy.then(() => cy.apiPublica({
      url: '/auth/me', headers: { Authorization: `Bearer ${tokenOrg}` }
    })).then(({ body }) => {
      orgId = body.organizationId
      expect(orgId).to.be.a('string')
    })
    cy.then(() => cy.apiPublica({
      url: '/org/needs', headers: { Authorization: `Bearer ${tokenOrg}` }, failOnStatusCode: false
    })).its('status').should('eq', 403)

    cy.paso(3, 'El administrador revisa la acreditación y aprueba la organización')
    cy.get('[data-cy=login-email]').type(Cypress.expose('adminEmail') ?? 'admin@chileaid.cl')
    cy.contrasenaSeed().then((password) => {
      cy.get('[data-cy=login-password]').type(password, { log: false })
    })
    cy.get('[data-cy=login-submit]').click()
    cy.location('pathname').should('eq', '/admin')
    cy.visitar('/admin/orgs')
    cy.contains('li', nombre).contains('button', 'Ver detalle').click()
    cy.get('[role=dialog]').within(() => {
      cy.contains(archivo).should('be.visible')
      cy.contains('a', 'Ver').invoke('attr', 'href').then((url) => {
        cy.request(url).its('status').should('eq', 200)
      })
      cy.intercept('POST', '**/admin/orgs/*/approve').as('aprobarOrg')
      cy.contains('button', 'Aprobar organización').click()
    })
    cy.wait('@aprobarOrg').its('response.statusCode').should('eq', 200)

    cy.paso(4, 'La misma sesión de la organización permite operar tras la aprobación')
    cy.then(() => cy.apiPublica({
      url: '/org/profile', headers: { Authorization: `Bearer ${tokenOrg}` }
    })).then(({ body }) => {
      expect(body.id).to.equal(orgId)
      expect(body.estado).to.equal('activa')
      expect(body.documentacion).to.equal(archivo)
    })
    cy.then(() => cy.apiPublica({
      url: '/org/needs', headers: { Authorization: `Bearer ${tokenOrg}` }
    })).its('status').should('eq', 200)
  })
})

describe('E2E-9: Organización gestiona inventario (CU-08 / IT-7 / IT-8)', () => {
  const CORREO_OTRA_ORG = 'cruzroja.angol@chileaid.cl'

  function tokenDeOtraOrg() {
    return cy.task('leerToken', CORREO_OTRA_ORG, { log: false }).then((guardado) => {
      if (guardado) return guardado
      return cy.contrasenaSeed().then((contrasena) =>
        cy
          .apiPublica({
            method: 'POST',
            url: '/auth/login',
            body: { email: CORREO_OTRA_ORG, password: contrasena },
            failOnStatusCode: false,
            log: false
          })
          .then(({ status, body }) => {
            if (status === 429) {
              cy.log('Límite de login alcanzado: se espera un minuto')
              cy.wait(61000, { log: false })
              return tokenDeOtraOrg()
            }
            expect(status, `login de ${CORREO_OTRA_ORG}`).to.equal(200)
            return cy
              .task(
                'guardarToken',
                { email: CORREO_OTRA_ORG, token: body.access_token },
                { log: false }
              )
              .then(() => body.access_token)
          })
      )
    })
  }

  /** Registra un aporte y confirma su recepción: así se genera stock (CU-05/CU-07). */
  function recibirAporte(needId, cantidad) {
    return cy
      .api('donante', {
        method: 'POST',
        url: '/donations',
        body: { items: [{ needId, cantidad }] }
      })
      .then(({ status, body }) => {
        expect(status, 'precondición: aporte creado').to.equal(201)
        return body.codigoSeguimiento
      })
      .then((codigo) =>
        cy
          .api('organizacion', {
            method: 'POST',
            url: '/org/receptions/confirm',
            body: { codigo }
          })
          .its('status')
          .should('eq', 200)
      )
  }

  /**
   * `/centers/{id}/needs` trae el insumo sin `id`; el `insumoId` que exigen
   * `/org/stock` y `POST /org/lots` se resuelve del catálogo de la org.
   */
  function cargarInsumoDelCatalogo() {
    cy.api('organizacion', { url: '/org/catalog/insumos' }).then(({ body }) => {
      cy.get('@necesidad').then((necesidad) => {
        const insumo = body.find((i) => i.nombre === necesidad.insumo.nombre)
        expect(insumo, 'precondición: insumo en catálogo').to.exist
        cy.wrap({ ...necesidad, insumoId: insumo.id }).as('necesidad')
      })
    })
  }

  /** Chip de stock del insumo dado dentro de la sección «Stock disponible». */
  function cardStock(nombre) {
    return cy
      .contains('h2', 'Stock disponible')
      .closest('section')
      .contains('li', nombre)
  }

  it('TC-CU08-01 consulta el stock derivado y descuenta una salida registrada en la UI', () => {
    const CANTIDAD_RECIBIDA = 3
    const CANTIDAD_SALIDA = 2
    const DESTINO = 'Sector norte'

    cy.paso(1, 'Prepara una recepción conocida para comprobar el stock derivado')
    cy.necesidad('Pañales').as('necesidad')
    cargarInsumoDelCatalogo()
    cy.get('@necesidad').then((necesidad) => {
      expect(necesidad.faltan, 'precondición: cupo en la necesidad').to.be.at.least(
        CANTIDAD_RECIBIDA
      )
      cy.api('organizacion', { url: '/org/stock' }).then(({ body }) => {
        const antes =
          body.find((s) => s.insumoId === necesidad.insumoId)?.cantidadDisponible ?? 0
        cy.wrap(antes).as('disponibleAntes')
      })
    })
    cy.api('organizacion', { url: '/org/lots' }).its('body').as('lotesAntes')
    cy.get('@necesidad').then((necesidad) => {
      recibirAporte(necesidad.id, CANTIDAD_RECIBIDA)
    })
    cy.get('@necesidad').then((necesidad) => {
      cy.get('@disponibleAntes').then((antes) => {
        cy.api('organizacion', { url: '/org/stock' }).then(({ body }) => {
          expect(
            body.find((s) => s.insumoId === necesidad.insumoId)
          ).to.have.property('cantidadDisponible', antes + CANTIDAD_RECIBIDA)
        })
      })
    })

    cy.paso(2, 'Accede a la vista de distribución e inventario')
    cy.iniciarSesion('organizacion')
    cy.visitar('/org/distribution')
    cy.contains('h1', 'Distribución de inventario').should('be.visible')
    cy.get('@necesidad').then((necesidad) => {
      cy.get('@disponibleAntes').then((antes) => {
        cardStock(necesidad.insumo.nombre)
          .find('p.text-4xl')
          .should('have.text', String(antes + CANTIDAD_RECIBIDA))
        cardStock(necesidad.insumo.nombre).should(
          'contain.text',
          `${necesidad.insumo.unidad} disponibles`
        )
      })
    })

    cy.paso(3, 'Consulta el historial de lotes antes de registrar una salida')
    cy.get('@lotesAntes').then((lotesAntes) => {
      cy.contains('h2', 'Historial de lotes')
        .closest('section')
        .within(() => {
          if (lotesAntes.length === 0) {
            cy.contains('Aún no has registrado ninguna distribución.').should('be.visible')
          } else {
            cy.get('li').should('have.length', lotesAntes.length)
          }
        })
    })

    cy.paso(4, 'Registra una salida desde el modal')
    cy.get('@necesidad').then((necesidad) => {
      cy.contains('button', 'Registrar distribución').click()
      cy.get('.fixed.inset-0').within(() => {
        cy.contains('h2', 'Registrar distribución').should('be.visible')
        cy.get('#lot-insumo').select(necesidad.insumoId)
        cy.get('#lot-cantidad').type(String(CANTIDAD_SALIDA))
        cy.get('#lot-tipo').select('enviado_a_terreno')
        cy.get('#lot-destino').type(DESTINO)
        cy.contains('button', 'Registrar salida').click()
      })
    })
    cy.get('.fixed.inset-0').should('not.exist')

    cy.paso(5, 'El stock disponible baja y el lote aparece en el historial')
    cy.get('@necesidad').then((necesidad) => {
      cy.get('@disponibleAntes').then((antes) => {
        const esperado = antes + CANTIDAD_RECIBIDA - CANTIDAD_SALIDA
        cardStock(necesidad.insumo.nombre).find('p.text-4xl').should('have.text', String(esperado))
        cy.api('organizacion', { url: '/org/stock' }).then(({ body }) => {
          expect(body.find((s) => s.insumoId === necesidad.insumoId)).to.have.property(
            'cantidadDisponible',
            esperado
          )
        })
      })
    })
    cy.get('@lotesAntes').then((lotesAntes) => {
      cy.get('@necesidad').then((necesidad) => {
        cy.contains('h2', 'Historial de lotes')
          .closest('section')
          .find('li')
          .first()
          .should('contain.text', 'Enviado a terreno')
          .and('contain.text', necesidad.insumo.nombre)
          .and('contain.text', `${CANTIDAD_SALIDA} ${necesidad.insumo.unidad}`)
          .and('contain.text', `Destino: ${DESTINO}`)
        cy.api('organizacion', { url: '/org/lots' }).then(({ body }) => {
          expect(body).to.have.length(lotesAntes.length + 1)
          expect(body[0]).to.include({
            insumoId: necesidad.insumoId,
            cantidad: CANTIDAD_SALIDA,
            tipo: 'enviado_a_terreno',
            destino: DESTINO
          })
          const total = body.reduce((sum, l) => sum + l.cantidad, 0)
          cy.contains('p', `${total} unidades distribuidas`).should('be.visible')
        })
      })
    })
  })

  it('TC-CU08-02 impide que un donante acceda a la vista y a los endpoints de inventario', () => {
    cy.paso(1, 'Intenta abrir la vista de inventario con rol donante')
    cy.iniciarSesion('donante')
    cy.visitar('/org/distribution')
    cy.location('pathname').should('eq', '/login')
    cy.location('search').should('eq', '?redirect=/org/distribution')

    cy.paso(2, 'La API rechaza el acceso con 403 (y 401 sin sesión)')
    cy.api('donante', { url: '/org/stock', failOnStatusCode: false })
      .its('status')
      .should('eq', 403)
    cy.api('donante', { url: '/org/lots', failOnStatusCode: false })
      .its('status')
      .should('eq', 403)
    cy.apiPublica({ url: '/org/stock', failOnStatusCode: false })
      .its('status')
      .should('eq', 401)
  })

  it('TC-CU08-03 mantiene el insumo con stock 0 y rechaza despachar más del disponible', () => {
    const CANTIDAD = 2

    cy.paso(1, 'Deja un insumo con stock 0 tras una recepción y su salida completa')
    cy.necesidad('Calzado').as('necesidad')
    cargarInsumoDelCatalogo()
    cy.get('@necesidad').then((necesidad) => {
      expect(necesidad.faltan, 'precondición: cupo en la necesidad').to.be.at.least(CANTIDAD)
      cy.api('organizacion', { url: '/org/stock' }).then(({ body }) => {
        const previo = body.find((s) => s.insumoId === necesidad.insumoId)
        cy.wrap(previo ? previo.cantidadDisponible : 0).as('stockPrevio')
      })
    })
    // Si quedara stock de ejecuciones anteriores, se despacha primero para partir
    // de 0 y así observar el flujo completo recepción → salida.
    cy.get('@stockPrevio').then((stockPrevio) => {
      if (stockPrevio > 0) {
        cy.get('@necesidad').then((necesidad) => {
          cy.api('organizacion', {
            method: 'POST',
            url: '/org/lots',
            body: {
              insumoId: necesidad.insumoId,
              cantidad: stockPrevio,
              tipo: 'enviado_a_terreno',
              destino: 'Ajuste de inventario E2E'
            }
          })
            .its('status')
            .should('eq', 201)
        })
      }
    })
    cy.get('@necesidad').then((necesidad) => {
      recibirAporte(necesidad.id, CANTIDAD)
    })
    cy.get('@necesidad').then((necesidad) => {
      cy.api('organizacion', {
        method: 'POST',
        url: '/org/lots',
        body: {
          insumoId: necesidad.insumoId,
          cantidad: CANTIDAD,
          tipo: 'enviado_a_terreno',
          destino: `Salida total E2E ${Date.now()}`
        }
      })
        .its('status')
        .should('eq', 201)
    })

    cy.paso(2, 'El insumo con stock 0 sigue listado y la UI bloquea una salida excesiva')
    cy.iniciarSesion('organizacion')
    cy.visitar('/org/distribution')
    cy.get('@necesidad').then((necesidad) => {
      cardStock(necesidad.insumo.nombre).find('p.text-4xl').should('have.text', '0')
      cardStock(necesidad.insumo.nombre).should(
        'contain.text',
        `${necesidad.insumo.unidad} disponibles`
      )
      cy.contains('button', 'Registrar distribución').click()
      cy.get('.fixed.inset-0').within(() => {
        cy.get('#lot-insumo').select(necesidad.insumoId)
        cy.get('#lot-cantidad').type('1')
        cy.contains('Solo hay 0 disponibles').should('be.visible')
        cy.contains('button', 'Registrar salida').should('be.disabled')
        cy.contains('button', 'Cancelar').click()
      })
    })
    cy.get('.fixed.inset-0').should('not.exist')

    cy.paso(3, 'El backend rechaza la salida excesiva con 422')
    cy.get('@necesidad').then((necesidad) => {
      cy.api('organizacion', {
        method: 'POST',
        url: '/org/lots',
        body: {
          insumoId: necesidad.insumoId,
          cantidad: 1,
          tipo: 'enviado_a_terreno',
          destino: 'Exceso E2E'
        },
        failOnStatusCode: false
      }).then(({ status, body }) => {
        expect(status).to.equal(422)
        expect(body.detail).to.equal('Stock insuficiente (disponible 0)')
      })
    })
  })

  it('TC-CU08-04 muestra inventario vacío cuando el centro aún no tiene recepciones', () => {
    cy.paso(1, 'Verifica la precondición: centro activo sin recepciones confirmadas')
    tokenDeOtraOrg().then((token) => {
      cy.wrap(token).as('tokenOtraOrg')
      cy.request({
        url: `${Cypress.expose('apiUrl')}/org/stock`,
        headers: { Authorization: `Bearer ${token}` }
      }).then(({ status, body }) => {
        expect(status).to.equal(200)
        expect(body, 'precondición: sin stock recibido').to.deep.equal([])
      })
    })

    cy.paso(2, 'Accede a la vista de distribución e inventario vacío')
    cy.get('@tokenOtraOrg').then((token) => {
      cy.setCookie('chileaid_token', token, { log: false })
      cy.setCookie('chileaid_role', 'org', { log: false })
    })
    cy.visitar('/org/distribution')
    cy.contains('h1', 'Distribución de inventario').should('be.visible')
    cy.contains('0 unidades distribuidas').should('be.visible')
    cy.contains('No hay stock disponible para distribuir.').should('be.visible')
    cy.contains('Aún no has registrado ninguna distribución.').should('be.visible')

    cy.paso(3, 'Ambos endpoints devuelven listas vacías')
    cy.get('@tokenOtraOrg').then((token) => {
      cy.request({
        url: `${Cypress.expose('apiUrl')}/org/lots`,
        headers: { Authorization: `Bearer ${token}` }
      }).then(({ status, body }) => {
        expect(status).to.equal(200)
        expect(body).to.deep.equal([])
      })
    })
  })
})

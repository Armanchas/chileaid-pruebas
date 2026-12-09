const { defineConfig } = require('cypress')

const tokens = {}

module.exports = defineConfig({
  defaultBrowser: 'chrome',

  video: true,
  videoCompression: 32,
  screenshotOnRunFailure: true,
  trashAssetsBeforeRuns: true,

  viewportWidth: 1280,
  viewportHeight: 800,
  defaultCommandTimeout: 10000,
  scrollBehavior: 'center',

  reporter: 'cypress-mochawesome-reporter',
  reporterOptions: {
    reportDir: 'cypress/reports',
    reportPageTitle: 'ChileAid — Pruebas E2E',
    charts: true,
    embeddedScreenshots: true,
    inlineAssets: true,
    saveAllAttempts: false
  },

  expose: {
    apiUrl: 'http://localhost:8000',
    cuentas: {
      donante: 'pedro.soto@gmail.com',
      organizacion: 'municipalidad.concepcion@chileaid.cl'
    },
    centro: 'Centro de Acopio Municipalidad de Concepción'
  },

  e2e: {
    baseUrl: 'http://localhost:3000',
    specPattern: 'cypress/e2e/**/*.cy.js',
    setupNodeEvents(on, config) {
      require('cypress-mochawesome-reporter/plugin')(on)

      on('task', {
        leerToken: (email) => tokens[email] ?? null,
        guardarToken: ({ email, token }) => {
          tokens[email] = token
          return null
        }
      })

      return config
    }
  }
})

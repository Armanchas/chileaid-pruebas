import 'cypress-mochawesome-reporter/register'
import './commands'

afterEach(() => cy.pausa(2))

# language: es
Característica: Vincular centro a emergencia
  Como organización receptora
  Quiero asociar o desvincular mi centro de acopio respecto a una emergencia activa
  Para que mi centro aparezca en los filtros y agregados de esa campaña

  Escenario: TC-CU20-01 Vinculación exitosa de centro a emergencia activa
    Dado una organización activa con centro sin emergencia y una emergencia activa
    Cuando vincula su centro a la emergencia activa
    Entonces el centro queda asociado a la emergencia
    Y la emergencia incrementa su total de centros vinculados a 1

  Escenario: TC-CU20-02 Vinculación rechazada a emergencia cerrada
    Dado una organización activa con centro sin emergencia y una emergencia cerrada
    Cuando intenta vincular su centro a la emergencia cerrada
    Entonces el sistema rechaza la vinculación por estar cerrada
    Y el centro permanece sin emergencia asociada

  Escenario: TC-CU20-03 Desvincular el centro dejando la emergencia vacía
    Dado una organización activa con centro vinculado a una emergencia activa
    Cuando desvincula su centro de la emergencia
    Entonces el centro queda sin emergencia asociada conservando sus datos
    Y la emergencia pasa a tener 0 centros vinculados

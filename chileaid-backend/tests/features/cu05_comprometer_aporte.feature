# language: es
Característica: Comprometer aporte
  Como donante con sesión iniciada
  Quiero comprometer insumos para un centro
  Para reservar el cupo y recibir un código de seguimiento

  Antecedentes:
    Dado un donante autenticado y un centro con dos necesidades activas

  Escenario: TC-CU05-01 Aporte a dos necesidades del mismo centro
    Cuando compromete 50 litros de agua y 20 kilos de arroz
    Entonces el aporte se acepta y queda pendiente con código de seguimiento
    Y lo comprometido aumenta en ambas necesidades sin aumentar lo recibido
    Y el aporte aparece en su seguimiento y en las recepciones pendientes

  Escenario: TC-CU05-02 Sobrepasar la meta disponible
    Dado que la necesidad de agua tiene meta 500 y comprometido 200
    Cuando compromete 301 unidades de agua
    Entonces el aporte se rechaza por superar el restante de 300
    Y no se registra ningún aporte ni se modifica lo comprometido

  Escenario: TC-CU05-03 Comprometer exactamente el restante y rechazar cero
    Dado que la necesidad de agua tiene meta 500 y comprometido 200
    Cuando compromete 300 unidades de agua
    Entonces el aporte se acepta y la necesidad queda completada al 100 por ciento
    Cuando intenta comprometer otra unidad de agua
    Entonces la necesidad completada rechaza nuevos aportes
    Cuando intenta comprometer cero unidades de arroz
    Entonces la cantidad cero se rechaza y solo permanece el aporte aceptado

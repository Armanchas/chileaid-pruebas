# language: es
Característica: Cancelar aporte
  Como donante particular
  Quiero anular un aporte pendiente que no he entregado
  Para liberar el cupo comprometido y reabrir la necesidad si estaba completa

  Escenario: TC-CU18-01 Cancelación exitosa reabre una necesidad completada
    Dado un donante con un aporte pendiente que completó una necesidad
    Cuando cancela ese aporte
    Entonces el aporte queda en estado "cancelada"
    Y el cupo se libera reabriendo la necesidad a estado "activa"

  Escenario: TC-CU18-02 Rechazo al intentar cancelar un aporte ajeno
    Dado un donante con sesión iniciada frente a un aporte pendiente de otro donante
    Cuando intenta cancelar el aporte ajeno
    Entonces el sistema rechaza la cancelación por no encontrarlo
    Y el aporte ajeno permanece en estado "pendiente"

  Escenario: TC-CU18-03 Rechazo al intentar cancelar un aporte ya recibido
    Dado un donante con un aporte en estado "recibido"
    Cuando intenta cancelar el aporte ya recibido
    Entonces el sistema rechaza la cancelación por conflicto
    Y el aporte permanece en estado "recibido"

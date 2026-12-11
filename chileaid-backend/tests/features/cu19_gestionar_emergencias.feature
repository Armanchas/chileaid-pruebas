# language: es
Característica: Gestionar emergencias
  Como administrador del sistema
  Quiero crear, listar y cerrar emergencias
  Para agrupar los centros de acopio y controlar qué campañas están activas

  Escenario: TC-CU19-01 Creación de emergencia exitosa
    Dado un administrador con sesión iniciada
    Cuando crea una emergencia de tipo "incendio" llamada "Incendio forestal Valparaíso 2026" en "Valparaíso"
    Entonces el sistema la registra en estado "activa" sin centros vinculados
    Y la emergencia aparece en el listado público de emergencias activas

  Escenario: TC-CU19-02 Creación rechazada por tipo inválido
    Dado un administrador con sesión iniciada
    Cuando intenta crear una emergencia con tipo inválido "tsunami"
    Entonces el sistema rechaza la creación por validación
    Y no queda ninguna emergencia registrada

  Escenario: TC-CU19-03 Cierre límite al intentar cerrar una emergencia ya cerrada
    Dado un administrador con sesión iniciada
    Y una emergencia activa con un centro vinculado
    Cuando cierra la emergencia por primera vez
    Entonces la emergencia pasa a estado "cerrada" conservando su centro vinculado
    Y deja de aparecer en el listado público de emergencias activas
    Cuando intenta cerrar la misma emergencia por segunda vez
    Entonces el sistema rechaza el segundo cierre por conflicto

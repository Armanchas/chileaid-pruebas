# language: es
Característica: Hacer seguimiento de aporte
  Como donante particular
  Quiero revisar el estado de mis aportes comprometidos
  Para conocer su código de seguimiento, destino y estado actual

  Escenario: TC-CU06-01 Listado exitoso de aportes propios
    Dado un donante con aportes en estado "pendiente" y "recibido"
    Cuando consulta el seguimiento de sus aportes
    Entonces visualiza sus 2 aportes ordenados del más reciente al más antiguo
    Y cada aporte incluye su código de seguimiento, destino y detalle de insumos

  Escenario: TC-CU06-02 Acceso denegado a usuario que no es donante
    Dado una organización con sesión iniciada
    Cuando intenta consultar el seguimiento de aportes de donante
    Entonces el sistema rechaza el acceso por falta de permisos

  Escenario: TC-CU06-03 Donante sin aportes registrados
    Dado un donante con sesión iniciada sin aportes
    Cuando consulta el seguimiento de sus aportes
    Entonces recibe un listado vacío con total 0

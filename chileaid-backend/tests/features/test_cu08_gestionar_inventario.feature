# language: es
Característica: Gestionar inventario (CU-08)

  Escenario: TC-CU08-01 Consulta de stock exitosa
    Dado un centro con 300 unidades recibidas y 100 distribuidas de "Agua embotellada"
    Cuando la organización consulta el inventario
    Entonces el stock disponible de "Agua embotellada" es 200
    Y el historial muestra 1 lote distribuido

  Escenario: TC-CU08-02 Acceso al inventario denegado por rol
    Dado un donante autenticado
    Cuando el donante intenta consultar el stock de la organización
    Entonces el sistema deniega el acceso con estado 403

  Escenario: TC-CU08-03 Inventario límite: stock exactamente en cero
    Dado un centro con 300 unidades recibidas de "Agua TC0803"
    Cuando la organización registra una salida de 300 unidades de "Agua TC0803"
    Y la organización consulta el inventario
    Entonces el insumo "Agua TC0803" aparece con stock disponible 0
    Cuando la organización registra una salida de 1 unidad de "Agua TC0803"
    Entonces el sistema rechaza el despacho con estado 422

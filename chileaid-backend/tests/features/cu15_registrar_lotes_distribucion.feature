# language: es
Característica: Registrar lotes de distribución y despachos (CU-15)
  Como organización receptora
  Quiero registrar salidas de insumos de mi centro
  Para distribuir el stock disponible hacia terreno o beneficiarios

  Escenario: TC-CU15-01 Registro de lote de distribución exitoso
    Dado una organización con centro "ambos" y 300 unidades recibidas de "Agua embotellada"
    Cuando registra una salida de 40 unidades de "Agua embotellada" tipo "enviado_a_terreno" con destino "Sector Penco"
    Entonces el sistema registra el lote con 40 unidades y destino "Sector Penco"
    Y el stock disponible de "Agua embotellada" queda en 260

  Escenario: TC-CU15-02 Rechazo por stock insuficiente y tipo de salida no permitido
    Dado una organización con centro "centro_acopio" y 10 unidades recibidas de "Frazadas"
    Cuando registra una salida de 11 unidades de "Frazadas" tipo "enviado_a_terreno" con destino "Albergue Sur"
    Entonces el sistema rechaza el despacho con estado 422 y el mensaje "Stock insuficiente (disponible 10)"
    Y no se registra ningún lote
    Cuando registra una salida de 2 unidades de "Frazadas" tipo "entregado_a_beneficiario" con destino "Albergue Sur"
    Entonces el sistema rechaza el despacho con estado 422 y el mensaje "El tipo de centro no permite esta salida de distribución"
    Y el stock disponible de "Frazadas" sigue en 10

  Escenario: TC-CU15-03 Despacho del total disponible y rechazo de una unidad adicional
    Dado una organización con centro "punto_distribucion" y 25 unidades recibidas de "Pañales"
    Cuando registra una salida de 25 unidades de "Pañales" tipo "entregado_a_beneficiario" con destino "Familia Rojas"
    Entonces el sistema registra el lote con 25 unidades y destino "Familia Rojas"
    Y el stock disponible de "Pañales" queda en 0
    Cuando registra una salida de 1 unidad de "Pañales" tipo "entregado_a_beneficiario" con destino "Familia Rojas"
    Entonces el sistema rechaza el despacho con estado 422 y el mensaje "Stock insuficiente (disponible 0)"
    Y el inventario sigue mostrando "Pañales" con stock disponible 0

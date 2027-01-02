# language: es
Característica: Gestionar catálogo global de insumos
  Como administrador del sistema
  Quiero dar de alta y de baja los insumos estandarizados
  Para que las organizaciones publiquen sus necesidades con un catálogo común

  Antecedentes:
    Dado un administrador con sesión iniciada

  Escenario: TC-CU12-01 Alta de insumo exitosa
    Cuando crea el insumo "Pañales" de categoría "higiene" con unidad "paquetes"
    Entonces el insumo "Pañales" queda activo en el catálogo
    Y una organización puede elegir "Pañales" al publicar una necesidad

  Escenario: TC-CU12-02 Alta rechazada por nombre duplicado
    Dado el catálogo tiene el insumo activo "Agua embotellada"
    Cuando crea el insumo "AGUA EMBOTELLADA" de categoría "agua" con unidad "litros"
    Entonces el sistema rechaza el alta por duplicado
    Y el catálogo sigue con un solo insumo llamado "Agua embotellada"

  Escenario: TC-CU12-03 Baja bloqueada por una necesidad activa y reactivación posterior
    Dado el insumo "Frazada polar" está en una necesidad activa de una organización
    Cuando intenta dar de baja el insumo
    Entonces el sistema rechaza la baja por conflicto
    Cuando la organización cierra su necesidad y el administrador da de baja el insumo
    Entonces el insumo ya no aparece en el catálogo
    Cuando crea el insumo "frazada polar" de categoría "abrigo" con unidad "cajas"
    Entonces el insumo se reactiva con el mismo identificador y unidad "cajas"

# language: es
Característica: Gestionar lista de necesidades
  Como organización receptora
  Quiero crear y editar las necesidades de mi centro de acopio
  Para que los donantes sepan qué insumos se requieren

  Antecedentes:
    Dada una organización activa con sesión iniciada y un centro registrado

  Escenario: TC-CU03-01 Creación de necesidad exitosa
    Dado el insumo "Pañales" del catálogo sin necesidad activa en el centro
    Cuando crea una necesidad de "Pañales" por 200 unidades con urgencia "alta"
    Entonces el sistema la registra en estado "activa" sin compromisos y con cobertura 0
    Y la necesidad de "Pañales" aparece en la consulta pública del centro

  Escenario: TC-CU03-02 Creación rechazada por insumo duplicado activo
    Dado el insumo "Agua embotellada" con una necesidad activa en el centro
    Cuando intenta crear una necesidad de "Agua embotellada" por 100 unidades con urgencia "media"
    Entonces el sistema rechaza la creación por conflicto
    Y el centro mantiene una sola necesidad activa de "Agua embotellada"

  Escenario: TC-CU03-03 Edición en el límite de lo comprometido
    Dada una necesidad de "Agua embotellada" con 500 unidades requeridas y 200 comprometidas
    Cuando cambia la cantidad requerida a 200
    Entonces el sistema acepta el cambio con cobertura 100 y la necesidad sigue "activa"
    Cuando cambia la cantidad requerida a 199
    Entonces el sistema rechaza el cambio indicando el mínimo de 200
    Y la necesidad conserva 200 unidades requeridas

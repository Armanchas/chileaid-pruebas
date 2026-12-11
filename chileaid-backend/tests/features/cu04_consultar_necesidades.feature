# language: es
Característica: Consultar necesidades
  Como donante
  Quiero filtrar los centros de acopio y ver sus necesidades
  Para decidir a qué centro aportar

  Antecedentes:
    Dado el centro "Centro de Acopio Bomberos Los Ángeles" de la región "Bío Bío" con una necesidad activa de "Pañales" y una cerrada de "Frazadas"
    Y el centro "Centro Talca" de la región "Maule"

  Escenario: TC-CU04-01 Consulta de necesidades exitosa
    Cuando el donante filtra el listado por la región "Bío Bío"
    Entonces el listado muestra solo el centro "Centro de Acopio Bomberos Los Ángeles" con su cobertura y estado
    Cuando abre el detalle del centro "Centro de Acopio Bomberos Los Ángeles"
    Entonces ve su dirección, horario y contacto
    Y las necesidades activas del centro son solo "Pañales", con cantidad, urgencia y cobertura

  Escenario: TC-CU04-02 Consulta de centro inexistente
    Cuando el donante abre el detalle de un centro que no existe
    Entonces el sistema responde que el centro no fue encontrado

  Escenario: TC-CU04-03 Consulta límite con filtros sin resultados
    Cuando el donante filtra el listado por la región "Arica y Parinacota" y el estado "cerrado"
    Entonces el sistema responde una lista vacía sin error

# language: es
Característica: Localizar centros de acopio cercanos
  Como donante particular
  Quiero filtrar los centros de acopio por región y emergencia
  Para ubicar en el mapa los que están cerca de mi zona

  Antecedentes:
    Dado una emergencia activa llamada "Incendio Biobío 2026"
    Y los siguientes centros de acopio georreferenciados:
      | centro         | region  | emergencia           |
      | Centro Penco   | Biobío  | Incendio Biobío 2026 |
      | Centro Lota    | Biobío  | Incendio Biobío 2026 |
      | Centro Chillán | Biobío  |                      |
      | Centro Talca   | Maule   |                      |

  Escenario: TC-CU10-01 Filtro por región y emergencia exitoso
    Cuando el usuario filtra los centros por la región "Biobío" y la emergencia "Incendio Biobío 2026"
    Entonces el sistema entrega los centros "Centro Penco, Centro Lota"
    Y cada centro entregado tiene latitud y longitud para ubicarlo en el mapa

  Escenario: TC-CU10-02 Ningún centro cumple los filtros
    Cuando el usuario filtra los centros por la región "Atacama"
    Entonces el sistema entrega una lista vacía de centros

  Escenario: TC-CU10-03 Centro creado sin coordenadas se ubica por su dirección
    Dado una organización aprobada de "Biobío" sin centro registrado
    Y el servicio de geocodificación ubica la dirección en -36.8270, -73.0503
    Cuando la organización crea su centro en "Barros Arana 500" de "Concepción" sin indicar coordenadas
    Entonces el servicio de geocodificación recibe la consulta "Barros Arana 500, Concepción, Chile"
    Y el usuario que filtra por la región "Biobío" ve ese centro en -36.8270, -73.0503

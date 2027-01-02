# language: es
Característica: Visualizar información en el mapa
  Como donante particular
  Quiero ver los centros como marcadores con su estado y sus necesidades urgentes
  Para decidir a qué centro conviene aportar

  Escenario: TC-CU11-01 Visualización de marcadores exitosa
    Dado un centro georreferenciado "Centro Coronel" de la organización "Fundación Sur"
    Y el centro necesita "Frazada polar" con urgencia "media" y "Agua purificada" con urgencia "alta"
    Cuando el usuario carga los centros del mapa
    Entonces el marcador de "Centro Coronel" muestra su organización, zona, cobertura y estado "critico"
    Y sus necesidades urgentes aparecen en el orden "Agua purificada, Frazada polar"
    Y el usuario puede abrir el detalle del centro con sus necesidades

  Escenario: TC-CU11-02 Centro sin coordenadas omitido del mapa
    Dado una organización aprobada de "Biobío" sin centro registrado
    Y el servicio de geocodificación no encuentra la dirección
    Cuando la organización crea su centro en "Calle Inexistente 999" de "Coronel" sin indicar coordenadas
    Entonces el centro no tiene coordenadas para dibujar su marcador
    Y el centro sigue apareciendo en el listado con su nombre, organización y zona

  Esquema del escenario: TC-CU11-03 Estado de saturación en los bordes de cobertura
    Dado un centro georreferenciado "Centro Borde" de la organización "Fundación Sur"
    Y el centro necesita 100 unidades de "Agua purificada"
    Y un donante compromete <cantidad> unidades para esa necesidad
    Cuando el usuario carga los centros del mapa
    Entonces el marcador de "Centro Borde" muestra cobertura <cobertura> y estado "<estado>"

    Ejemplos:
      | cantidad | cobertura | estado       |
      | 0        | 0         | critico      |
      | 1        | 1         | en_capacidad |
      | 100      | 100       | cerrado      |

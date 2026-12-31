# language: es
Característica: Acceso según la aprobación de la organización
  Esquema del escenario: Una organización no aprobada no puede operar
    Dado una organización en estado "<estado>" con sesión iniciada
    Cuando intenta consultar sus necesidades
    Entonces se rechaza el acceso operativo con estado 403

    Ejemplos:
      | estado    |
      | pendiente |
      | rechazada |
      | inactiva  |

  Escenario: Una organización pendiente puede completar su acreditación
    Dado una organización en estado "pendiente" con sesión iniciada
    Cuando consulta su perfil y sus documentos
    Entonces puede consultar ambos sin recibir acceso operativo

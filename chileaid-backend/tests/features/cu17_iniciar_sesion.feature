# language: es
Característica: Iniciar sesión
  Como usuario registrado
  Quiero autenticarme con mi email y contraseña
  Para acceder a las funciones de mi rol

  Esquema del escenario: TC-CU17-01 Inicio de sesión exitoso
    Dado un usuario registrado como "<rol>"
    Cuando inicia sesión con su contraseña correcta
    Entonces el sistema le entrega una sesión con el rol "<rol>"

    Ejemplos:
      | rol   |
      | donor |
      | org   |
      | admin |

  Esquema del escenario: TC-CU17-02 Credenciales incorrectas
    Dado un usuario registrado como "donor"
    Cuando intenta ingresar con <caso>
    Entonces el sistema rechaza el acceso con el mensaje "Email o contraseña incorrectos"
    Y no se entrega ninguna sesión

    Ejemplos:
      | caso                          |
      | una contraseña incorrecta     |
      | un email que no está inscrito |

  Escenario: TC-CU17-03 Sexto intento dentro del mismo minuto
    Dado un usuario registrado como "donor"
    Y el límite de intentos de inicio de sesión está activo
    Cuando falla 5 intentos seguidos
    Y vuelve a intentarlo con su contraseña correcta
    Entonces el sistema bloquea el intento por exceso de solicitudes
    Cuando pasa la ventana de un minuto
    Y inicia sesión con su contraseña correcta
    Entonces el sistema le entrega una sesión con el rol "donor"

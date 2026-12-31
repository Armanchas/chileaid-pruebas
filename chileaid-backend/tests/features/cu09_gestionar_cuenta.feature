# language: es
Característica: Gestionar cuenta de usuario
  Esquema del escenario: TC-CU09-01 Actualizar los datos de contacto
    Dado una cuenta de "<actor>" con sesión iniciada
    Cuando actualiza sus datos con el correo "nuevo@prueba.cl"
    Entonces los datos nuevos quedan guardados
    Y puede iniciar sesión usando el nuevo correo

    Ejemplos:
      | actor        |
      | donante      |
      | organización |

  Esquema del escenario: TC-CU09-02 Rechazar un correo ocupado
    Dado una cuenta de "<actor>" con sesión iniciada
    Y el correo "ocupado@prueba.cl" pertenece a otra cuenta
    Cuando actualiza sus datos con el correo "ocupado@prueba.cl"
    Entonces se rechaza el correo ocupado sin cambiar el perfil

    Ejemplos:
      | actor        |
      | donante      |
      | organización |

  Esquema del escenario: TC-CU09-03 Rechazar un contacto vacío después de recortar espacios
    Dado una cuenta de "<actor>" con sesión iniciada
    Cuando intenta guardar el nombre de contacto con solo espacios
    Entonces se solicita corregir el campo sin cambiar el perfil

    Ejemplos:
      | actor        |
      | donante      |
      | organización |

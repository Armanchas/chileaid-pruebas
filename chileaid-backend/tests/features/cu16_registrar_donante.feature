# language: es
Característica: Registrar donante particular
  Escenario: TC-CU16-01 Registro de donante con sesión inmediata
    Dado un visitante con datos válidos de donante
    Cuando solicita registrar su cuenta
    Entonces se crea el donante con su contraseña protegida
    Y recibe una sesión que permite consultar su perfil

  Escenario: TC-CU16-02 Un correo registrado no crea otra cuenta
    Dado un visitante con datos válidos de donante
    Y su correo ya pertenece a una organización
    Cuando solicita registrar su cuenta
    Entonces se rechaza el registro sin crear otra cuenta

  Escenario: TC-CU16-03 Contraseña en el mínimo permitido
    Dado un visitante con datos válidos de donante
    Y su contraseña y confirmación tienen exactamente 6 caracteres
    Cuando solicita registrar su cuenta
    Entonces se crea el donante con su contraseña protegida
    Y recibe una sesión que permite consultar su perfil

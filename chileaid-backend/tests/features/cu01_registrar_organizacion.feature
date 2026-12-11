# language: es
Característica: Registrar organización receptora
  Como representante de una organización
  Quiero solicitar el registro de mi institución
  Para quedar pendiente de aprobación

  Escenario: TC-CU01-01 Registro exitoso sin iniciar sesión
    Dado un formulario de organización con datos válidos
    Cuando solicita el registro de la organización
    Entonces la solicitud se acepta con código 201
    Y se crea la cuenta representante y la organización pendiente
    Y el registro no entrega una sesión

  Escenario: TC-CU01-02 Email duplicado
    Dado un formulario de organización con datos válidos
    Y el email de contacto ya está registrado
    Cuando solicita el registro de la organización
    Entonces la solicitud se rechaza con código 409
    Y no se crea una cuenta ni una organización adicional

  Escenario: TC-CU01-03 RUT omitido y región en el borde del catálogo
    Dado un formulario sin RUT para la región "Magallanes y de la Antártica Chilena"
    Cuando solicita el registro de la organización
    Entonces la solicitud se acepta con código 201
    Y la organización queda pendiente con RUT nulo
    Cuando solicita otro registro para la región "Magallanes"
    Entonces la solicitud se rechaza con código 422
    Y solo permanece el primer registro

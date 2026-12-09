# language: es
Característica: Estado del backend
  Para saber que el sistema está disponible
  Como equipo de desarrollo
  Quiero consultar la raíz de la API

  Escenario: La API responde que está funcionando
    Cuando consulto la raíz de la API
    Entonces la respuesta es 200
    Y el mensaje es "Backend is running"

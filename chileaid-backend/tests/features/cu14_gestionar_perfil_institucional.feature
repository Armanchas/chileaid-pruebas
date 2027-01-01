# language: es
Característica: Gestionar perfil e información institucional (CU-14)
  Como organización receptora
  Quiero consultar y actualizar el perfil de mi institución y adjuntar documentos de acreditación
  Para mantener vigentes mis datos de contacto y antecedentes

  Escenario: TC-CU14-01 Consultar el perfil y actualizar los datos de contacto
    Dado una organización activa "Fundación Ayuda Sur" con RUT "76.123.456-7" y tipo "centro_acopio" con sesión iniciada
    Y el documento "estatutos.pdf" registrado para la organización
    Cuando consulta su perfil institucional
    Entonces el perfil muestra la identidad "Fundación Ayuda Sur", tipo "centro_acopio", RUT "76.123.456-7" y estado "activa"
    Y el perfil muestra la fecha de registro y el documento "estatutos.pdf"
    Cuando actualiza sus datos de contacto a "Carolina Díaz", "carolina@ayudasur.cl", "+56922223333" y región "Biobío"
    Entonces los datos de contacto quedan guardados con el email de acceso "carolina@ayudasur.cl"
    Y la identidad de la organización permanece sin cambios

  Escenario: TC-CU14-02 Rechazar un email de contacto en uso por otra cuenta
    Dado una organización activa "Fundación Ayuda Sur" con RUT "76.123.456-7" y tipo "centro_acopio" con sesión iniciada
    Y la cuenta "ocupada@prueba.cl" pertenece a otra cuenta
    Cuando actualiza sus datos de contacto a "Carolina Díaz", "ocupada@prueba.cl", "+56922223333" y región "Biobío"
    Entonces el sistema rechaza el cambio con estado 409 y el mensaje "El email ya está en uso por otra cuenta"
    Y los datos de contacto y el email de acceso permanecen sin cambios

  Escenario: TC-CU14-03 Adjuntar un documento de acreditación y habilitar su descarga
    Dado una organización activa "Fundación Ayuda Sur" con RUT "76.123.456-7" y tipo "centro_acopio" con sesión iniciada
    Y un almacenamiento de documentos disponible
    Cuando solicita una URL de subida para el documento "certificado.pdf"
    Entonces el sistema entrega una URL prefirmada de subida para la organización
    Cuando registra el documento "certificado.pdf" de tipo "pdf" con la clave entregada
    Entonces el perfil y el listado de la organización muestran el documento "certificado.pdf" con URL de descarga
    Y el administrador puede consultar el documento "certificado.pdf" de la organización

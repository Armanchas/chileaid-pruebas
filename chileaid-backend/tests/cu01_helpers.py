def datos_registro(**cambios):
    datos = {
        "nombre": "Fundación Manos Unidas",
        "tipoCentro": "centro_acopio",
        "rut": "76.543.210-9",
        "direccion": "Av. Siempre Viva 742",
        "contactoNombre": "Laura Méndez",
        "email": "nueva.org@chileaid.cl",
        "telefono": "+56987654321",
        "region": "Biobío",
        "password": "secreta123",
        "confirmPassword": "secreta123",
    }
    datos.update(cambios)
    return datos

from app.models import Center, Insumo, InsumoCategory, Need, UserRole


def preparar_aporte(db, crear_usuario, crear_organizacion):
    donante = crear_usuario("pedro.soto@prueba.cl")
    representante = crear_usuario("org@prueba.cl", role=UserRole.ORG)
    organizacion = crear_organizacion(representante)
    centro = Center(
        organization_id=organizacion.id,
        nombre="Centro de prueba",
        zona="Biobío",
        direccion="Av. Siempre Viva 742",
        latitud=-37.47,
        longitud=-72.35,
    )
    agua = Insumo(nombre="Agua", categoria=InsumoCategory.AGUA, unidad="litros")
    arroz = Insumo(nombre="Arroz", categoria=InsumoCategory.ALIMENTOS, unidad="kg")
    necesidades = [
        Need(
            center=centro,
            insumo=agua,
            cantidad_requerida=500,
            cantidad_comprometida=200,
        ),
        Need(center=centro, insumo=arroz, cantidad_requerida=100),
    ]
    db.add_all(necesidades)
    db.commit()
    return donante, necesidades

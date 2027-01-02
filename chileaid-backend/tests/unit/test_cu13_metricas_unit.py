from datetime import date, datetime, timedelta, timezone

import pytest

from app.models import (
    CenterStatus,
    DistributionLot,
    Donation,
    DonationStatus,
    EmergencyStatus,
    LotSalida,
    OrganizationStatus,
    UserRole,
)
from app.services.stats_service import get_platform_stats, get_public_stats

pytestmark = pytest.mark.unit


@pytest.fixture
def escenario(db, crear_usuario, crear_organizacion, crear_centro, crear_emergencia, crear_insumo):
    activa = crear_organizacion(crear_usuario("activa@prueba.cl", role=UserRole.ORG))
    crear_organizacion(
        crear_usuario("pendiente@prueba.cl", role=UserRole.ORG),
        estado=OrganizationStatus.PENDIENTE,
    )
    crear_organizacion(
        crear_usuario("rechazada@prueba.cl", role=UserRole.ORG),
        estado=OrganizationStatus.RECHAZADA,
    )
    centro = crear_centro(activa)
    crear_centro(activa, nombre="Centro cerrado", estado=CenterStatus.CERRADO)
    crear_emergencia()
    crear_emergencia(nombre="Cerrada", estado=EmergencyStatus.CERRADA)

    ana = crear_usuario("ana@prueba.cl")
    beto = crear_usuario("beto@prueba.cl")
    carla = crear_usuario("carla@prueba.cl")
    ahora = datetime.now(timezone.utc)
    donaciones = [
        (ana, DonationStatus.PENDIENTE, ahora - timedelta(days=1)),
        (ana, DonationStatus.RECIBIDO, ahora - timedelta(days=30)),
        (beto, DonationStatus.RECIBIDO, ahora - timedelta(days=2)),
        (carla, DonationStatus.CANCELADA, ahora - timedelta(days=1)),
    ]
    for i, (donante, estado, fecha) in enumerate(donaciones):
        db.add(
            Donation(
                donor_id=donante.id,
                codigo_seguimiento=f"CA-TEST{i}",
                estado=estado,
                created_at=fecha,
            )
        )

    insumo = crear_insumo()
    for cantidad in (3, 7):
        db.add(
            DistributionLot(
                center_id=centro.id,
                insumo_id=insumo.id,
                cantidad=cantidad,
                tipo=LotSalida.ENVIADO_A_TERRENO,
                destino="Sector Penco",
                fecha=date(2026, 12, 1),
            )
        )
    db.commit()


def test_get_public_stats_cuenta_solo_lo_vigente(db, escenario):
    valores = {s.id: s.value for s in get_public_stats(db)}

    assert valores == {"centros": 1, "donantes": 2, "aportes": 3, "emergencias": 1}


def test_get_public_stats_sin_datos_devuelve_ceros(db):
    stats = get_public_stats(db)

    assert [s.id for s in stats] == ["centros", "donantes", "aportes", "emergencias"]
    assert all(s.value == 0 for s in stats)
    assert all(s.label for s in stats)


def test_get_platform_stats_agrega_las_metricas_globales(db, escenario):
    stats = get_platform_stats(db)

    assert stats.organizaciones_activas == 1
    assert stats.organizaciones_pendientes == 1
    assert stats.donaciones_totales == 3
    assert stats.donaciones_ultimos_7_dias == 2
    assert stats.emergencias_activas == 1
    assert stats.centros_operativos == 1
    assert stats.entregas_realizadas == 2


def test_get_platform_stats_sin_datos_devuelve_ceros(db):
    stats = get_platform_stats(db)

    assert all(v == 0 for v in stats.model_dump().values())

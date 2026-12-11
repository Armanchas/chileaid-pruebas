import re

from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import func, select

from app.models import Donation, DonationItem, NeedStatus
from tests.cu05_helpers import preparar_aporte

scenarios("../features/cu05_comprometer_aporte.feature")


@given("un donante autenticado y un centro con dos necesidades activas",
       target_fixture="contexto")
def centro_preparado(db, crear_usuario, crear_organizacion, autenticar):
    donante, necesidades = preparar_aporte(db, crear_usuario, crear_organizacion)
    return {
        "necesidades": necesidades,
        "headers": autenticar(donante.email),
    }


@given("que la necesidad de agua tiene meta 500 y comprometido 200")
def cupo_inicial(contexto):
    agua = contexto["necesidades"][0]
    assert agua.cantidad_requerida == 500
    assert agua.cantidad_comprometida == 200


def comprometer(client, contexto, cantidades):
    return client.post("/donations", headers=contexto["headers"], json={
        "items": [
            {"needId": str(necesidad.id), "cantidad": cantidad}
            for necesidad, cantidad in zip(contexto["necesidades"], cantidades)
        ]
    })


@when("compromete 50 litros de agua y 20 kilos de arroz", target_fixture="respuesta")
def aporte_multiple(client, contexto):
    return comprometer(client, contexto, [50, 20])


@when(parsers.parse("compromete {cantidad:d} unidades de agua"),
      target_fixture="respuesta")
def aportar_agua(client, contexto, cantidad):
    return comprometer(client, contexto, [cantidad])


@when("intenta comprometer otra unidad de agua", target_fixture="respuesta")
def aportar_completada(client, contexto):
    return comprometer(client, contexto, [1])


@when("intenta comprometer cero unidades de arroz", target_fixture="respuesta")
def aportar_cero(client, contexto):
    arroz = contexto["necesidades"][1]
    return client.post("/donations", headers=contexto["headers"], json={
        "items": [{"needId": str(arroz.id), "cantidad": 0}]
    })


@then("el aporte se acepta y queda pendiente con código de seguimiento")
def aporte_pendiente(respuesta):
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    assert datos["estado"] == "pendiente"
    assert re.fullmatch(r"CA-[A-F0-9]{8}", datos["codigoSeguimiento"])
    assert datos["confirmadoAt"] is None
    assert len(datos["items"]) == 2


@then("lo comprometido aumenta en ambas necesidades sin aumentar lo recibido")
def cantidades_reservadas(db, contexto):
    agua, arroz = contexto["necesidades"]
    db.refresh(agua)
    db.refresh(arroz)
    assert agua.cantidad_comprometida == 250
    assert arroz.cantidad_comprometida == 20
    assert agua.cantidad_recibida == arroz.cantidad_recibida == 0


@then("el aporte aparece en su seguimiento y en las recepciones pendientes")
def aporte_visible(client, contexto, respuesta, autenticar):
    seguimiento = client.get("/donations", headers=contexto["headers"])
    assert seguimiento.status_code == 200
    assert seguimiento.json()["total"] == 1
    assert seguimiento.json()["items"][0]["id"] == respuesta.json()["id"]
    recepciones = client.get("/org/receptions/pending",
                            headers=autenticar("org@prueba.cl"))
    assert recepciones.status_code == 200
    assert len(recepciones.json()) == 1
    assert recepciones.json()[0]["codigoSeguimiento"] == respuesta.json()["codigoSeguimiento"]


@then("el aporte se rechaza por superar el restante de 300")
def sobrestock_rechazado(respuesta, contexto):
    assert respuesta.status_code == 422
    detalle = respuesta.json()["detail"]
    assert str(contexto["necesidades"][0].id) in detalle
    assert "disponible 300" in detalle


@then("no se registra ningún aporte ni se modifica lo comprometido")
def sin_cambios(db, contexto):
    agua, arroz = contexto["necesidades"]
    db.refresh(agua)
    db.refresh(arroz)
    assert agua.cantidad_comprometida == 200
    assert arroz.cantidad_comprometida == 0
    assert agua.estado == arroz.estado == NeedStatus.ACTIVA
    assert db.scalar(select(func.count()).select_from(Donation)) == 0
    assert db.scalar(select(func.count()).select_from(DonationItem)) == 0


@then("el aporte se acepta y la necesidad queda completada al 100 por ciento")
def meta_completada(respuesta, db, contexto):
    assert respuesta.status_code == 201, respuesta.text
    agua = contexto["necesidades"][0]
    db.refresh(agua)
    assert agua.estado == NeedStatus.COMPLETADA
    assert agua.cantidad_comprometida == agua.cantidad_requerida == 500
    assert agua.cantidad_recibida == 0


@then("la necesidad completada rechaza nuevos aportes")
def completada_rechazada(respuesta):
    assert respuesta.status_code == 422
    assert "no está activa" in respuesta.json()["detail"]


@then("la cantidad cero se rechaza y solo permanece el aporte aceptado")
def cero_rechazado(respuesta, db, contexto):
    assert respuesta.status_code == 422
    assert any(error["loc"][-1] == "cantidad" for error in respuesta.json()["detail"])
    assert db.scalar(select(func.count()).select_from(Donation)) == 1
    assert db.scalar(select(func.count()).select_from(DonationItem)) == 1
    agua, arroz = contexto["necesidades"]
    db.refresh(agua)
    db.refresh(arroz)
    assert agua.cantidad_comprometida == 500
    assert arroz.cantidad_comprometida == 0

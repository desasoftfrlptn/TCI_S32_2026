from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlmodel import Session, select

from app.database import engine
from app.jwt_utils import crear_token
from app.models.mantenimiento import Maquina, MantenimientoPreventivo, UsoRepuesto
from app.models.stock import MovimientoStock, Repuesto, Reserva
from app.models.usuario import RolUsuario, Usuario
from app.repositories import preventivos as repo
from app.repositories.gerencia import sumar_unidades_consumidas
from main import app

RUTA = "/api/mantenimientos-preventivos"


@pytest.fixture
def escenario(session):
    codigo = f"HU008-{uuid4().hex}"
    # Usar conexiones reales para que el JWT y los bloqueos se prueben entre sesiones.
    with Session(engine) as db:
        db.add(Maquina(codigo=codigo, tag="HU008", nombre="Máquina de pruebas HU-008"))
        db.add(Repuesto(codigo=codigo, nombre="Repuesto de pruebas HU-008", stock_fisico=10))
        usuarios = [Usuario(nombre=rol.value, email=f"{codigo}-{rol.value}@example.test",
                            password_hash="solo-pruebas-jwt", rol=rol) for rol in RolUsuario]
        db.add_all(usuarios)
        db.flush()
        ids = [usuario.id for usuario in usuarios]
        headers = {usuario.rol: {"Authorization": f"Bearer {crear_token(usuario.id)}"} for usuario in usuarios}
        db.commit()
    try:
        with TestClient(app, raise_server_exceptions=False) as cliente:
            yield cliente, codigo, headers
    finally:
        with Session(engine) as db:
            for modelo in (MovimientoStock, UsoRepuesto, Reserva):
                db.execute(delete(modelo).where(modelo.codigo_repuesto == codigo))
            db.execute(delete(MantenimientoPreventivo).where(MantenimientoPreventivo.codigo_maquina == codigo))
            db.execute(delete(Repuesto).where(Repuesto.codigo == codigo))
            db.execute(delete(Maquina).where(Maquina.codigo == codigo))
            db.execute(delete(Usuario).where(Usuario.id.in_(ids)))
            db.commit()


def planificar(escenario):
    cliente, codigo, headers = escenario
    respuesta = cliente.post(RUTA, headers=headers[RolUsuario.ENCARGADO], json={
        "codigoMaquina": codigo, "fechaProgramada": "2026-12-04", "descripcion": "  Revisar bomba  ",
    })
    assert respuesta.status_code == 201, respuesta.text
    plan = respuesta.json()
    assert plan["estado"] == "planificado"
    assert plan["codigoMaquina"] == codigo
    assert plan["descripcion"] == "Revisar bomba"
    assert plan["fechaProgramada"] == "2026-12-04"
    return plan["id"]


def reservar(escenario, preventivo_id, rol=RolUsuario.MANTENIMIENTO, cantidad=4):
    cliente, codigo, headers = escenario
    return cliente.post("/reservas", headers=headers[rol], json={
        "mantenimientoPreventivoId": preventivo_id, "codigoRepuesto": codigo,
        "cantidad": cantidad, "motivo": "Inspección preventiva",
    })


def preparar_consumo(escenario):
    cliente, _, headers = escenario
    preventivo_id = planificar(escenario)
    creada = reservar(escenario, preventivo_id)
    assert creada.status_code == 201, creada.text
    assert creada.json()["mantenimientoPreventivoId"] == preventivo_id
    reserva_id = creada.json()["id"]
    assert cliente.post(f"{RUTA}/{preventivo_id}/iniciar", headers=headers[RolUsuario.MANTENIMIENTO]).status_code == 200
    return preventivo_id, reserva_id


def test_flujo_hu008_y_estadisticas(escenario):
    cliente, codigo, headers = escenario
    tecnico = headers[RolUsuario.MANTENIMIENTO]
    jefe = headers[RolUsuario.ENCARGADO]
    preventivo_id = planificar(escenario)
    ruta = f"{RUTA}/{preventivo_id}"
    assert any(maquina["codigo"] == codigo for maquina in cliente.get(f"{RUTA}/maquinas", headers=jefe).json())
    assert cliente.get(ruta, headers=tecnico).json()["id"] == preventivo_id
    assert any(plan["id"] == preventivo_id for plan in cliente.get(RUTA, params={"estado": "planificado"}, headers=tecnico).json())
    assert cliente.post(f"{ruta}/finalizar", headers=tecnico).status_code == 409
    reserva = reservar(escenario, preventivo_id, RolUsuario.ENCARGADO).json()
    reserva_id = reserva["id"]
    assert (reserva["stockFisico"], reserva["stockReservado"], reserva["stockDisponible"]) == (10, 4, 6)
    consumir = f"{ruta}/reservas/{reserva_id}/utilizar"
    assert cliente.post(consumir, headers=tecnico).status_code == 409
    assert cliente.post(f"{ruta}/iniciar", headers=tecnico).json()["estado"] == "en_curso"
    assert cliente.post(f"{ruta}/iniciar", headers=tecnico).status_code == 409
    assert reservar(escenario, preventivo_id).status_code == 409
    assert cliente.post(f"{ruta}/finalizar", headers=tecnico).status_code == 409
    assert [item["id"] for item in cliente.get(f"{ruta}/reservas", headers=tecnico).json()] == [reserva_id]
    assert cliente.post(consumir, headers=tecnico, json={"cantidad": 1}).status_code == 422
    with Session(engine) as db:
        antes = sumar_unidades_consumidas(db)

    respuesta = cliente.post(consumir, headers=tecnico)
    assert respuesta.status_code == 201, respuesta.text
    consumo = respuesta.json()
    assert (consumo["cantidad"], consumo["stockFisico"], consumo["stockReservado"], consumo["stockDisponible"]) == (4, 6, 0, 6)
    assert consumo["estado"] == "consumida"
    assert cliente.post(consumir, headers=tecnico).status_code == 409
    assert cliente.post(f"/reservas/{reserva_id}/liberar", headers=jefe).status_code == 409

    with Session(engine) as db:
        uso = db.exec(select(UsoRepuesto).where(UsoRepuesto.codigo_repuesto == codigo)).one()
        salida = db.exec(select(MovimientoStock).where(MovimientoStock.codigo_repuesto == codigo,
                                                     MovimientoStock.tipo == "salida")).one()
        assert (uso.id, uso.reparacion_id, uso.reserva_id, uso.mantenimiento_preventivo_id, uso.cantidad) == (
            consumo["usoId"], None, reserva_id, preventivo_id, 4,
        )
        assert (salida.id, salida.cantidad, salida.referencia) == (
            consumo["movimientoId"], 4, f"preventivo:{preventivo_id};reserva:{reserva_id};uso:{uso.id}",
        )
        assert sumar_unidades_consumidas(db) == antes + 4

    assert cliente.post(f"{ruta}/finalizar", headers=tecnico).json()["estado"] == "finalizado"
    assert cliente.post(f"{ruta}/finalizar", headers=tecnico).status_code == 409
    assert cliente.post(consumir, headers=tecnico).status_code == 409
    assert reservar(escenario, preventivo_id).status_code == 409


def test_reservas_ajenas_historicas_y_liberadas(escenario):
    cliente, codigo, headers = escenario
    tecnico = headers[RolUsuario.MANTENIMIENTO]
    jefe = headers[RolUsuario.ENCARGADO]
    preventivo_id, reserva_id = preparar_consumo(escenario)
    otro_plan, otra_reserva = preparar_consumo(escenario)
    ruta = f"{RUTA}/{preventivo_id}/reservas"
    assert otro_plan != preventivo_id
    assert [item["id"] for item in cliente.get(ruta, headers=jefe).json()] == [reserva_id]
    assert cliente.post(f"{ruta}/{otra_reserva}/utilizar", headers=tecnico).status_code == 409
    assert cliente.post(f"{ruta}/99999999/utilizar", headers=tecnico).status_code == 404

    with Session(engine) as db:
        historica = Reserva(codigo_repuesto=codigo, cantidad=1, motivo="Reserva histórica")
        db.get(Repuesto, codigo).stock_reservado += 1
        db.add(historica)
        db.flush()
        historica_id = historica.id
        db.commit()

    assert cliente.post(f"{ruta}/{historica_id}/utilizar", headers=tecnico).status_code == 409
    assert cliente.post(f"/reservas/{historica_id}/liberar", headers=jefe).status_code == 200
    assert cliente.post(f"/reservas/{reserva_id}/liberar", headers=jefe).status_code == 200
    assert cliente.post(f"{ruta}/{reserva_id}/utilizar", headers=tecnico).status_code == 409
    assert cliente.post(f"{RUTA}/{preventivo_id}/finalizar", headers=tecnico).status_code == 200


@pytest.mark.parametrize("fallo", ["stock", "otras_reservas", "escritura"])
def test_consumo_inconsistente_o_error_revierte_todo(escenario, monkeypatch, fallo):
    cliente, codigo, headers = escenario
    preventivo_id, reserva_id = preparar_consumo(escenario)
    reservado = 4
    if fallo == "stock":
        with Session(engine) as db:
            reservado = 3
            db.get(Repuesto, codigo).stock_reservado = reservado
            db.commit()
    elif fallo == "otras_reservas":
        with Session(engine) as db:
            db.add(Reserva(codigo_repuesto=codigo, cantidad=1, motivo="Reserva histórica sin respaldo suficiente"))
            db.commit()
    else:
        guardar = repo.guardar_consumo

        def fallar_despues_de_escribir(*args):
            guardar(*args)
            raise RuntimeError("Error simulado después de flush de consumo y movimiento")

        monkeypatch.setattr(repo, "guardar_consumo", fallar_despues_de_escribir)

    respuesta = cliente.post(f"{RUTA}/{preventivo_id}/reservas/{reserva_id}/utilizar",
                             headers=headers[RolUsuario.MANTENIMIENTO])
    assert respuesta.status_code == (500 if fallo == "escritura" else 409), respuesta.text
    with Session(engine) as db:
        stock = db.get(Repuesto, codigo)
        assert (stock.stock_fisico, stock.stock_reservado) == (10, reservado)
        assert db.get(Reserva, reserva_id).estado == "activa"
        assert db.exec(select(UsoRepuesto).where(UsoRepuesto.codigo_repuesto == codigo)).all() == []
        movimientos = db.exec(select(MovimientoStock).where(MovimientoStock.codigo_repuesto == codigo)).all()
        assert [movimiento.tipo for movimiento in movimientos] == ["reserva"]


def test_permisos_jwt_y_datos_invalidos(escenario):
    cliente, codigo, headers = escenario
    preventivo_id, reserva_id = preparar_consumo(escenario)
    detalle = f"{RUTA}/{preventivo_id}"
    liberar = f"/reservas/{reserva_id}/liberar"
    solo_tecnico = [f"{detalle}/iniciar", f"{detalle}/finalizar", f"{detalle}/reservas/{reserva_id}/utilizar"]
    consultas = [RUTA, f"{RUTA}/maquinas", detalle, f"{detalle}/reservas"]
    plan = {"codigoMaquina": codigo, "fechaProgramada": "2026-12-04", "descripcion": "Prueba"}
    reserva = {"mantenimientoPreventivoId": preventivo_id, "codigoRepuesto": codigo, "cantidad": 1, "motivo": "Prueba"}
    operaciones = [("GET", ruta, None) for ruta in consultas] + [
        ("POST", RUTA, plan), ("POST", "/reservas", reserva), ("POST", liberar, None),
        *(("POST", ruta, None) for ruta in solo_tecnico),
    ]
    for metodo, ruta, datos in operaciones:
        assert cliente.request(metodo, ruta, json=datos).status_code == 401
        assert cliente.request(metodo, ruta, json=datos, headers={"Authorization": "Bearer invalido"}).status_code == 401
        for rol in (RolUsuario.OPERARIO, RolUsuario.GERENCIA):
            assert cliente.request(metodo, ruta, headers=headers[rol], json=datos).status_code == 403

    tecnico = headers[RolUsuario.MANTENIMIENTO]
    jefe = headers[RolUsuario.ENCARGADO]
    assert cliente.post(RUTA, headers=tecnico, json=plan).status_code == 403
    assert cliente.post(liberar, headers=tecnico).status_code == 403
    for ruta in solo_tecnico:
        assert cliente.post(ruta, headers=jefe).status_code == 403
    assert cliente.post(RUTA, headers=jefe, json={**plan, "descripcion": "   "}).status_code == 422
    assert cliente.post(RUTA, headers=jefe, json={**plan, "codigoMaquina": "INEXISTENTE"}).status_code == 404
    assert cliente.get(f"{RUTA}/99999999", headers=jefe).status_code == 404
    assert cliente.get(f"{RUTA}/0", headers=jefe).status_code == 422
    assert cliente.get(RUTA, headers=jefe, params={"estado": "otro"}).status_code == 422
    assert reservar(escenario, 99999999).status_code == 404
    del reserva["mantenimientoPreventivoId"]
    assert cliente.post("/reservas", headers=jefe, json=reserva).status_code == 422


@pytest.mark.parametrize("accion", ["consumir", "liberar", "finalizar"])
def test_carreras_de_consumo(escenario, accion):
    _, codigo, headers = escenario
    preventivo_id, reserva_id = preparar_consumo(escenario)
    ruta = f"{RUTA}/{preventivo_id}"
    consumo = f"{ruta}/reservas/{reserva_id}/utilizar", RolUsuario.MANTENIMIENTO
    segunda = {
        "consumir": consumo,
        "liberar": (f"/reservas/{reserva_id}/liberar", RolUsuario.ENCARGADO),
        "finalizar": (f"{ruta}/finalizar", RolUsuario.MANTENIMIENTO),
    }[accion]
    barrera = Barrier(2, timeout=10)

    def operar(operacion):
        url, rol = operacion
        with TestClient(app) as cliente:
            barrera.wait()
            return cliente.post(url, headers=headers[rol]).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        primero = executor.submit(operar, consumo)
        segundo = executor.submit(operar, segunda)
        resultados = primero.result(timeout=20), segundo.result(timeout=20)

    if accion == "consumir":
        assert sorted(resultados) == [201, 409]
    elif accion == "liberar":
        assert resultados in ((201, 409), (409, 200))
    else:
        assert resultados in ((201, 200), (201, 409))

    liberada = accion == "liberar" and resultados[1] == 200
    finalizado = accion == "finalizar" and resultados[1] == 200
    with Session(engine) as db:
        repuesto = db.get(Repuesto, codigo)
        assert (repuesto.stock_fisico, repuesto.stock_reservado) == (10 if liberada else 6, 0)
        assert db.get(Reserva, reserva_id).estado == ("liberada" if liberada else "consumida")
        assert db.get(MantenimientoPreventivo, preventivo_id).estado == ("finalizado" if finalizado else "en_curso")
        usos = db.exec(select(UsoRepuesto).where(UsoRepuesto.reserva_id == reserva_id)).all()
        movimientos = db.exec(select(MovimientoStock).where(MovimientoStock.codigo_repuesto == codigo)).all()
        assert len(usos) == (0 if liberada else 1)
        assert sorted(movimiento.tipo for movimiento in movimientos) == (
            ["liberacion_reserva", "reserva"] if liberada else ["reserva", "salida"]
        )

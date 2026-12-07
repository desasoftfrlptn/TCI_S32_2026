from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
import qrcode
from fastapi.testclient import TestClient
from PIL import Image, ImageChops
from sqlalchemy import delete
from sqlmodel import Session, select

from app.database import engine
from app.jwt_utils import crear_token
from app.models.mantenimiento import Incidencia, IncidenciaRepuesto, Maquina, MaquinaRepuesto, MantenimientoPreventivo
from app.models.stock import MovimientoStock, Repuesto, Reserva, Ubicacion
from app.models.usuario import RolUsuario, Usuario
from main import app


@pytest.fixture
def laboratorio(session):
    prefijo = f"LD06-{uuid4().hex}"
    with Session(engine) as db:
        usuarios = [
            Usuario(nombre=rol.value, email=f"{prefijo}-{rol.value}@example.test",
                    password_hash="pruebas-jwt", rol=rol)
            for rol in RolUsuario
        ]
        db.add_all(usuarios)
        db.flush()
        ids = [usuario.id for usuario in usuarios]
        roles = {usuario.rol: {"Authorization": f"Bearer {crear_token(usuario.id)}"} for usuario in usuarios}
        db.commit()
    try:
        with TestClient(app) as cliente:
            yield cliente, prefijo, roles
    finally:
        with Session(engine) as db:
            maquinas = select(Maquina.codigo).where(Maquina.codigo.startswith(prefijo))
            incidencias = select(Incidencia.id).where(Incidencia.codigo_maquina.in_(maquinas))
            db.execute(delete(IncidenciaRepuesto).where(IncidenciaRepuesto.incidencia_id.in_(incidencias)))
            db.execute(delete(Incidencia).where(Incidencia.codigo_maquina.in_(maquinas)))
            for modelo in (MovimientoStock, Reserva):
                db.execute(delete(modelo).where(modelo.codigo_repuesto.startswith(prefijo)))
            db.execute(delete(MantenimientoPreventivo).where(MantenimientoPreventivo.codigo_maquina.in_(maquinas)))
            db.execute(delete(MaquinaRepuesto).where(MaquinaRepuesto.codigo_maquina.in_(maquinas)))
            db.execute(delete(Maquina).where(Maquina.codigo.in_(maquinas)))
            db.execute(delete(Repuesto).where(Repuesto.codigo.startswith(prefijo)))
            db.execute(delete(Ubicacion).where(Ubicacion.codigo.startswith(prefijo)))
            db.execute(delete(Usuario).where(Usuario.id.in_(ids)))
            db.commit()


def ficha(codigo):
    return {
        "codigo": codigo, "tag": "EJ-01", "nombre": "Envasadora de ensayo", "tipo": "Envasadora",
        "linea": "Línea 1", "area": "Producción", "estado": "Operativa",
    }


def test_rn07_alta_duplicado_y_consulta(laboratorio):
    cliente, codigo, roles = laboratorio
    encargado = roles[RolUsuario.ENCARGADO]
    datos = ficha(codigo)
    alta = cliente.post("/api/maquinas", headers=encargado, json=datos)
    assert alta.status_code == 201, alta.text
    assert alta.json() == datos

    duplicada = cliente.post("/api/maquinas", headers=encargado, json={**datos, "nombre": "Otro nombre"})
    assert duplicada.status_code == 409, duplicada.text
    with Session(engine) as db:
        assert db.get(Maquina, codigo).nombre == datos["nombre"]

    detalle = cliente.get(f"/api/maquinas/{codigo}", headers=roles[RolUsuario.OPERARIO])
    assert detalle.status_code == 200, detalle.text
    assert detalle.json() == datos
    listado = cliente.get("/api/maquinas", headers=roles[RolUsuario.MANTENIMIENTO])
    assert listado.status_code == 200, listado.text
    assert datos in listado.json()


@pytest.mark.parametrize("campo,valor", [("codigo", "M/Q"), ("nombre", "  "), ("tag", ""), ("tipo", " ")])
def test_rn07_valida_campos_obligatorios(laboratorio, campo, valor):
    cliente, codigo, roles = laboratorio
    respuesta = cliente.post("/api/maquinas", headers=roles[RolUsuario.ENCARGADO], json={**ficha(codigo), campo: valor})
    assert respuesta.status_code == 422, respuesta.text
    with Session(engine) as db:
        assert db.get(Maquina, codigo) is None


def test_rn07_alta_transaccional_y_permisos(laboratorio):
    cliente, codigo, roles = laboratorio
    encargado = roles[RolUsuario.ENCARGADO]
    repuesto = f"{codigo}-REP"
    datos = {
        **ficha(codigo), "repuestos_nuevos": [{"codigo": repuesto, "nombre": "Repuesto nuevo", "umbral_minimo": 2}],
    }
    assert cliente.get("/api/maquinas").status_code == 401
    assert cliente.post("/api/maquinas", json=datos).status_code == 401
    assert cliente.get(f"/api/maquinas/{codigo}/qr", params={"base_url": "http://localhost:5176"}).status_code == 401
    assert cliente.post("/api/maquinas", headers={"Authorization": "Bearer invalido"}, json=datos).status_code == 401
    for rol in (RolUsuario.OPERARIO, RolUsuario.MANTENIMIENTO, RolUsuario.GERENCIA):
        assert cliente.post("/api/maquinas", headers=roles[rol], json=datos).status_code == 403

    falta_repuesto = cliente.post("/api/maquinas", headers=encargado, json={
        **datos, "repuestos_existentes": [f"{codigo}-INEXISTENTE"],
    })
    assert falta_repuesto.status_code == 404, falta_repuesto.text
    assert cliente.post("/api/maquinas", headers=encargado, json={
        **datos, "repuestos_nuevos": datos["repuestos_nuevos"] * 2,
    }).status_code == 409
    assert cliente.post("/api/maquinas", headers=encargado, json={
        **datos, "repuestos_nuevos": [{**datos["repuestos_nuevos"][0], "umbral_minimo": -1}],
    }).status_code == 422

    with Session(engine) as db:
        assert db.get(Maquina, codigo) is None
        assert db.get(Repuesto, repuesto) is None
        assert db.get(MaquinaRepuesto, (codigo, repuesto)) is None

    assert cliente.post("/api/maquinas", headers=encargado, json=datos).status_code == 201
    agregar = f"/api/maquinas/{codigo}/repuestos"
    entrada = {"repuestos_nuevos": [{"codigo": f"{repuesto}-OTRO", "nombre": "Otro repuesto"}]}
    assert cliente.put(agregar, json=entrada).status_code == 401
    for rol in (RolUsuario.OPERARIO, RolUsuario.MANTENIMIENTO, RolUsuario.GERENCIA):
        assert cliente.put(agregar, headers=roles[rol], json=entrada).status_code == 403
    with Session(engine) as db:
        nuevo = db.get(Repuesto, repuesto)
        assert (nuevo.stock_fisico, nuevo.stock_reservado, nuevo.umbral_minimo) == (0, 0, 2)
        assert db.get(MaquinaRepuesto, (codigo, repuesto)) is not None
        assert db.get(Repuesto, f"{repuesto}-OTRO") is None
        assert db.get(MaquinaRepuesto, (codigo, f"{repuesto}-OTRO")) is None


def test_rn07_catalogo_compartido_qr_incidencia_y_preventivo(laboratorio):
    cliente, codigo, roles = laboratorio
    encargado = roles[RolUsuario.ENCARGADO]
    operario = roles[RolUsuario.OPERARIO]
    codigo_rep = f"{codigo}-REP"
    otro_rep = f"{codigo}-OTRO"
    ubicacion = f"{codigo}-A1"
    with Session(engine) as db:
        db.add(Ubicacion(codigo=ubicacion, descripcion="Estante A1"))
        db.flush()
        db.add(Repuesto(codigo=codigo_rep, nombre="Válvula", stock_fisico=10, stock_reservado=2, ubicacion_codigo=ubicacion))
        db.add(Repuesto(codigo=otro_rep, nombre="Junta", stock_fisico=5))
        db.commit()

    for ejemplar in (codigo, f"{codigo}-DOS"):
        alta = cliente.post("/api/maquinas", headers=encargado, json={
            **ficha(ejemplar), "repuestos_existentes": [codigo_rep],
        })
        assert alta.status_code == 201, alta.text
        consulta = cliente.get(f"/api/maquinas/{ejemplar}/repuestos", headers=operario)
        assert consulta.status_code == 200, consulta.text
        asociado, = consulta.json()
        assert (asociado["codigo"], asociado["nombre"]) == (codigo_rep, "Válvula")
        assert (asociado["stock_fisico"], asociado["stock_reservado"], asociado["stock_disponible"]) == (10, 2, 8)
        assert asociado["ubicacion"] == {"codigo": ubicacion, "descripcion": "Estante A1"}

    alta_historica = cliente.post("/api/maquinas", headers=encargado, json=ficha(f"{codigo}-OTRA"))
    assert alta_historica.status_code == 201, alta_historica.text
    ruta_repuestos = f"/api/maquinas/{codigo}/repuestos"
    for _ in range(2):
        agregado = cliente.put(ruta_repuestos, headers=encargado, json={"repuestos_existentes": [otro_rep]})
        assert agregado.status_code == 204, agregado.text
        assert agregado.content == b""
    assert {item["codigo"] for item in cliente.get(ruta_repuestos, headers=operario).json()} == {codigo_rep, otro_rep}
    assert cliente.get(f"/api/maquinas/{codigo}-OTRA/repuestos", headers=operario).json() == []

    ruta_qr = f"/api/maquinas/{codigo}/qr"
    qr = cliente.get(ruta_qr, headers=operario, params={"base_url": "http://localhost:5176"})
    assert qr.status_code == 200, qr.text
    assert qr.headers["content-type"] == "image/png"
    url_qr = f"http://localhost:5176/maquinas/{codigo}"
    esperado = qrcode.make(url_qr, error_correction=qrcode.constants.ERROR_CORRECT_M).get_image()
    generado = Image.open(BytesIO(qr.content))
    assert generado.size == esperado.size
    assert ImageChops.difference(generado.convert("RGB"), esperado.convert("RGB")).getbbox() is None
    assert cliente.get(ruta_qr, headers=operario, params={"base_url": "file:///tmp"}).status_code == 422

    codigo_qr = urlsplit(url_qr).path.rsplit("/", 1)[1]
    incidencia = cliente.post("/api/incidencias/", headers=operario, json={
        "codigo_maquina": codigo_qr, "descripcion": "Incidencia después de identificar el QR",
        "turno": "tarde", "codigos_repuestos": [codigo_rep],
    })
    assert incidencia.status_code == 201, incidencia.text
    assert incidencia.json()["codigos_repuestos"] == [codigo_rep]

    ruta = "/api/mantenimientos-preventivos"
    assert any(maquina["codigo"] == codigo for maquina in cliente.get(f"{ruta}/maquinas", headers=encargado).json())
    plan = cliente.post(ruta, headers=encargado, json={
        "codigoMaquina": codigo, "fechaProgramada": "2026-12-10", "descripcion": "Preventivo de ensayo",
    })
    assert plan.status_code == 201, plan.text
    reserva = cliente.post("/reservas", headers=roles[RolUsuario.MANTENIMIENTO], json={
        "mantenimientoPreventivoId": plan.json()["id"], "codigoRepuesto": codigo_rep,
        "cantidad": 1, "motivo": "Preventivo con repuesto compatible",
    })
    assert reserva.status_code == 201, reserva.text
    assert reserva.json()["stockDisponible"] == 7
    with Session(engine) as db:
        compatibles = db.exec(select(MaquinaRepuesto.codigo_maquina).where(MaquinaRepuesto.codigo_repuesto == codigo_rep)).all()
        assert set(compatibles) == {codigo, f"{codigo}-DOS"}
        assert db.get(IncidenciaRepuesto, (incidencia.json()["id"], codigo_rep)) is not None
        assert db.get(Repuesto, codigo_rep).stock_reservado == 3


def test_rn07_dos_altas_del_mismo_codigo(laboratorio):
    _, codigo, roles = laboratorio
    barrera = Barrier(2, timeout=10)

    def registrar(sufijo):
        with TestClient(app) as cliente:
            barrera.wait()
            return cliente.post("/api/maquinas", headers=roles[RolUsuario.ENCARGADO], json={
                **ficha(codigo), "repuestos_nuevos": [{"codigo": f"{codigo}-{sufijo}", "nombre": "Repuesto"}],
            }).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(registrar, ("A", "B"))) == [201, 409]
    with Session(engine) as db:
        asociados = db.exec(select(MaquinaRepuesto).where(MaquinaRepuesto.codigo_maquina == codigo)).all()
        repuestos = db.exec(select(Repuesto).where(Repuesto.codigo.startswith(codigo))).all()
        assert len(asociados) == len(repuestos) == 1
        assert asociados[0].codigo_repuesto == repuestos[0].codigo

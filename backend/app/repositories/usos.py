
from sqlmodel import Session, select

from app.models.mantenimiento import Incidencia, Reparacion, UsoRepuesto
from app.models.stock import MovimientoStock, Repuesto, Ubicacion


def listar_reparaciones(session: Session):
    consulta = (
        select(Reparacion, Incidencia)
        .join(Incidencia, Reparacion.incidencia_id == Incidencia.id)
        .where(Reparacion.estado == "en_reparacion")
        .order_by(Reparacion.id)
    )
    return session.exec(consulta).all()


def buscar_reparacion(session: Session, reparacion_id: int):
    consulta = (
        select(Reparacion, Incidencia)
        .join(Incidencia, Reparacion.incidencia_id == Incidencia.id)
        .where(Reparacion.id == reparacion_id)
    )
    return session.exec(consulta).first()


# Bloquear la reparación para evitar consumos durante su cierre.
def bloquear_reparacion(session: Session, reparacion_id: int):
    consulta = (
        select(Reparacion)
        .where(Reparacion.id == reparacion_id)
        .with_for_update()
    )
    return session.exec(consulta).first()


def buscar_repuesto(session: Session, codigo: str):
    repuesto = session.get(Repuesto, codigo)

    if repuesto is None:
        return None

    ubicacion = None

    if repuesto.ubicacion_codigo:
        ubicacion = session.get(
            Ubicacion,
            repuesto.ubicacion_codigo
        )

    return repuesto, ubicacion


def bloquear_repuesto(session: Session, codigo: str):
    consulta = (
        select(Repuesto)
        .where(Repuesto.codigo == codigo)
        .with_for_update()
    )
    return session.exec(consulta).first()


# LD-05: Registrar consumo y responsable de la operación.
def guardar_uso(
    session: Session,
    reparacion_id: int,
    codigo: str,
    cantidad: int,
    usuario_id: int | None = None
) -> UsoRepuesto:

    uso = UsoRepuesto(
        reparacion_id=reparacion_id,
        codigo_repuesto=codigo,
        cantidad=cantidad,
        usuario_id=usuario_id
    )

    session.add(uso)

    # Obtener el identificador sin confirmar la transacción.
    session.flush()

    movimiento = MovimientoStock(
        codigo_repuesto=codigo,
        tipo="salida",
        cantidad=cantidad,
        referencia=f"reparacion:{reparacion_id}",
        usuario_id=usuario_id
    )

    session.add(movimiento)

    return uso

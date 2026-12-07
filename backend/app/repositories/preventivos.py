
from sqlalchemy import func
from sqlmodel import Session, select

from app.models.mantenimiento import Maquina, MantenimientoPreventivo, UsoRepuesto
from app.models.stock import MovimientoStock, Repuesto, Reserva


def listar_maquinas(session: Session):
    return session.exec(
        select(Maquina).order_by(Maquina.nombre, Maquina.codigo)
    ).all()


def listar_preventivos(session: Session, estado: str | None):
    consulta = select(MantenimientoPreventivo, Maquina.nombre).join(
        Maquina,
        Maquina.codigo == MantenimientoPreventivo.codigo_maquina
    )

    if estado is not None:
        consulta = consulta.where(
            MantenimientoPreventivo.estado == estado
        )

    return session.exec(
        consulta.order_by(
            MantenimientoPreventivo.fecha_programada,
            MantenimientoPreventivo.id
        )
    ).all()


def bloquear_preventivo(session: Session, preventivo_id: int):
    return session.exec(
        select(MantenimientoPreventivo).where(
            MantenimientoPreventivo.id == preventivo_id
        ).with_for_update()
    ).first()


def listar_reservas(session: Session, preventivo_id: int):
    return session.exec(
        select(Reserva, Repuesto.nombre).join(
            Repuesto,
            Repuesto.codigo == Reserva.codigo_repuesto
        ).where(
            Reserva.mantenimiento_preventivo_id == preventivo_id
        ).order_by(Reserva.id)
    ).all()


def tiene_reservas_activas(
    session: Session,
    preventivo_id: int
) -> bool:

    return session.exec(
        select(Reserva.id).where(
            Reserva.mantenimiento_preventivo_id == preventivo_id,
            Reserva.estado == "activa"
        ).limit(1)
    ).first() is not None


def bloquear_reserva(session: Session, reserva_id: int):
    return session.exec(
        select(Reserva).where(
            Reserva.id == reserva_id
        ).with_for_update()
    ).first()


def sumar_reservas_activas(session: Session, codigo: str) -> int:
    return session.exec(
        select(
            func.coalesce(func.sum(Reserva.cantidad), 0)
        ).where(
            Reserva.codigo_repuesto == codigo,
            Reserva.estado == "activa"
        )
    ).one()


def guardar_consumo(
    session: Session,
    reserva: Reserva,
    preventivo_id: int,
    usuario_id: int | None = None
):
    # LD-05: registrar al responsable del consumo preventivo.
    uso = UsoRepuesto(
        mantenimiento_preventivo_id=preventivo_id,
        reserva_id=reserva.id,
        codigo_repuesto=reserva.codigo_repuesto,
        cantidad=reserva.cantidad,
        usuario_id=usuario_id,
    )

    session.add(uso)
    session.flush()

    movimiento = MovimientoStock(
        codigo_repuesto=reserva.codigo_repuesto,
        tipo="salida",
        cantidad=reserva.cantidad,
        referencia=(
            f"preventivo:{preventivo_id};"
            f"reserva:{reserva.id};"
            f"uso:{uso.id}"
        ),
        usuario_id=usuario_id,
    )

    session.add(movimiento)
    session.flush()

    return uso, movimiento

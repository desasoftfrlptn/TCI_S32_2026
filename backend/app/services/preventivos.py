
import logging

from sqlmodel import Session

from app.models.mantenimiento import Maquina, MantenimientoPreventivo
from app.repositories import preventivos as repo
from app.repositories.usos import bloquear_repuesto
from app.services.notificaciones_usos import notificar_cambio_parte_preventivo

from app.schemas.preventivos import (
    ConsumoReservaResponse,
    EstadoPreventivo,
    PlanificarPreventivoRequest,
    PreventivoResponse,
    ReservaPreventivoResponse,
)


logger = logging.getLogger(__name__)


class PreventivoNoEncontrado(Exception):
    pass


class ConflictoPreventivo(Exception):
    pass


def _respuesta(
    preventivo: MantenimientoPreventivo,
    nombre_maquina: str
) -> PreventivoResponse:

    return PreventivoResponse(
        id=preventivo.id,
        codigoMaquina=preventivo.codigo_maquina,
        nombreMaquina=nombre_maquina,
        descripcion=preventivo.descripcion,
        fechaProgramada=preventivo.fecha_programada,
        estado=preventivo.estado,
    )


def _obtener_preventivo(
    session: Session,
    preventivo_id: int,
    *,
    bloquear: bool = False
) -> MantenimientoPreventivo:

    preventivo = (
        repo.bloquear_preventivo(session, preventivo_id)
        if bloquear
        else session.get(MantenimientoPreventivo, preventivo_id)
    )

    if preventivo is None:
        raise PreventivoNoEncontrado(
            "El mantenimiento preventivo no existe"
        )

    return preventivo


def bloquear_planificable(
    session: Session,
    preventivo_id: int
) -> MantenimientoPreventivo:

    preventivo = _obtener_preventivo(
        session,
        preventivo_id,
        bloquear=True
    )

    if preventivo.estado != "planificado":
        raise ConflictoPreventivo(
            "Solo se pueden reservar repuestos para mantenimientos planificados"
        )

    return preventivo


def planificar(
    session: Session,
    datos: PlanificarPreventivoRequest
) -> PreventivoResponse:

    try:
        maquina = session.get(Maquina, datos.codigoMaquina)

        if maquina is None:
            raise PreventivoNoEncontrado(
                "La máquina indicada no existe"
            )

        preventivo = MantenimientoPreventivo(
            codigo_maquina=maquina.codigo,
            descripcion=datos.descripcion,
            fecha_programada=datos.fechaProgramada,
        )

        session.add(preventivo)
        session.flush()

        resultado = _respuesta(preventivo, maquina.nombre)

        session.commit()

        return resultado

    except Exception:
        session.rollback()
        raise


def listar(
    session: Session,
    estado: str | None
) -> list[PreventivoResponse]:

    return [
        _respuesta(preventivo, nombre)
        for preventivo, nombre
        in repo.listar_preventivos(session, estado)
    ]


def detalle(
    session: Session,
    preventivo_id: int
) -> PreventivoResponse:

    preventivo = _obtener_preventivo(
        session,
        preventivo_id
    )

    return _respuesta(
        preventivo,
        session.get(Maquina, preventivo.codigo_maquina).nombre
    )


def reservas(
    session: Session,
    preventivo_id: int
) -> list[ReservaPreventivoResponse]:

    _obtener_preventivo(session, preventivo_id)

    return [
        ReservaPreventivoResponse(
            id=reserva.id,
            codigoRepuesto=reserva.codigo_repuesto,
            nombreRepuesto=nombre,
            cantidad=reserva.cantidad,
            motivo=reserva.motivo,
            estado=reserva.estado,
        )
        for reserva, nombre
        in repo.listar_reservas(session, preventivo_id)
    ]


def cambiar_estado(
    session: Session,
    preventivo_id: int,
    nuevo_estado: EstadoPreventivo
) -> PreventivoResponse:

    try:
        preventivo = _obtener_preventivo(
            session,
            preventivo_id,
            bloquear=True
        )

        if nuevo_estado == "en_curso":

            if preventivo.estado != "planificado":
                raise ConflictoPreventivo(
                    "Solo se pueden iniciar mantenimientos planificados"
                )

        else:

            if preventivo.estado != "en_curso":
                raise ConflictoPreventivo(
                    "Solo se pueden finalizar mantenimientos en curso"
                )

            if repo.tiene_reservas_activas(session, preventivo_id):
                raise ConflictoPreventivo(
                    "Consumí las reservas activas o solicitá su liberación al Encargado"
                )

        preventivo.estado = nuevo_estado

        resultado = _respuesta(
            preventivo,
            session.get(Maquina, preventivo.codigo_maquina).nombre
        )

        session.commit()

        return resultado

    except Exception:
        session.rollback()
        raise


def utilizar_reserva(
    session: Session,
    preventivo_id: int,
    reserva_id: int,
    usuario_id: int | None = None
) -> ConsumoReservaResponse:

    try:
        # Orden compartido de bloqueos:
        # preventivo -> reserva -> repuesto.

        preventivo = _obtener_preventivo(
            session,
            preventivo_id,
            bloquear=True
        )

        if preventivo.estado != "en_curso":
            raise ConflictoPreventivo(
                "Solo se pueden utilizar reservas de mantenimientos en curso"
            )

        reserva = repo.bloquear_reserva(
            session,
            reserva_id
        )

        if reserva is None:
            raise PreventivoNoEncontrado(
                "La reserva no existe"
            )

        if reserva.mantenimiento_preventivo_id != preventivo_id:
            raise ConflictoPreventivo(
                "La reserva no pertenece a este mantenimiento preventivo"
            )

        if reserva.estado != "activa":
            raise ConflictoPreventivo(
                "La reserva ya no está activa"
            )

        repuesto = bloquear_repuesto(
            session,
            reserva.codigo_repuesto
        )

        cantidad = reserva.cantidad

        if (
            repuesto is None
            or not 0 < cantidad <= repuesto.stock_reservado <= repuesto.stock_fisico
            or repo.sumar_reservas_activas(
                session,
                repuesto.codigo
            ) > repuesto.stock_reservado
        ):
            raise ConflictoPreventivo(
                "Inconsistencia en el stock físico o reservado"
            )

        # RN-10: consumir la reserva.
        repuesto.stock_fisico -= cantidad
        repuesto.stock_reservado -= cantidad

        reserva.estado = "consumida"

        # LD-05: persistir el usuario responsable.
        uso, movimiento = repo.guardar_consumo(
            session,
            reserva,
            preventivo_id,
            usuario_id=usuario_id
        )

        # Capturar los datos antes de confirmar la transacción.
        uso_id = uso.id
        codigo_repuesto = repuesto.codigo
        stock_disponible = repuesto.stock_disponible

        resultado = ConsumoReservaResponse(
            usoId=uso_id,
            movimientoId=movimiento.id,
            mantenimientoPreventivoId=preventivo_id,
            reservaId=reserva_id,
            codigoRepuesto=codigo_repuesto,
            cantidad=cantidad,
            stockFisico=repuesto.stock_fisico,
            stockReservado=repuesto.stock_reservado,
            stockDisponible=stock_disponible,
        )

        session.commit()

    except Exception:
        session.rollback()
        raise

    # RN-09: notificar después de confirmar el consumo.
    try:
        notificar_cambio_parte_preventivo(
            session,
            uso_id=uso_id,
            preventivo_id=preventivo_id,
            reserva_id=reserva_id,
            codigo_repuesto=codigo_repuesto,
            cantidad=cantidad,
            usuario_id=usuario_id,
            stock_disponible=stock_disponible
        )

    except Exception:
        logger.exception(
            "No se pudo notificar el consumo preventivo %s",
            uso_id
        )

        session.rollback()

    return resultado

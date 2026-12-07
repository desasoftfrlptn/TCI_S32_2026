
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.auth_dependencies import requiere_roles
from app.database import get_session
from app.models.mantenimiento import MaquinaRepuesto
from app.models.stock import Repuesto, Reserva, MovimientoStock
from app.models.usuario import RolUsuario, Usuario
from app.repositories.usos import bloquear_repuesto
from app.schemas.reservas import CrearReservaRequest, ReservaCreadaResponse
from app.services.alertas_stock import notificar_alerta_umbral
from app.services.preventivos import ConflictoPreventivo, PreventivoNoEncontrado, bloquear_planificable
from app.services.notificaciones_reservas import (
    preparar_notificaciones_liberacion,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/reservas",
    tags=["Reservas"],
)


# ============================================================
# RN-05: CREAR RESERVA
# ============================================================

@router.post("", status_code=201, response_model=ReservaCreadaResponse, responses={
    401: {"description": "Autenticación requerida"}, 403: {"description": "Rol no autorizado"},
    404: {"description": "Repuesto o mantenimiento inexistente"},
    409: {"description": "Mantenimiento no planificado o stock insuficiente"},
})
def crear_reserva(
    datos: CrearReservaRequest,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles(
            RolUsuario.MANTENIMIENTO,
            RolUsuario.ENCARGADO,
        )
    ),
):
    motivo = datos.motivo.strip()

    if not motivo:
        raise HTTPException(
            status_code=422,
            detail="El motivo no puede estar vacío",
        )
        

    try:
        preventivo = bloquear_planificable(session, datos.mantenimientoPreventivoId)

        # El preventivo se bloquea antes que el repuesto.
        repuesto = bloquear_repuesto(session, datos.codigoRepuesto)

        if repuesto is None:
            raise HTTPException(
                status_code=404,
                detail="El repuesto no existe",
            )
         # Verificar que el repuesto pertenezca a la máquina.
        asociacion = session.get(
            MaquinaRepuesto,
            (preventivo.codigo_maquina, repuesto.codigo)
        )

        if asociacion is None:
            raise HTTPException(
                status_code=400,
                detail="El repuesto no está asociado a la máquina",
            )

        # No permitir reservas superiores al stock disponible.
        if datos.cantidad > repuesto.stock_disponible:
            raise HTTPException(
                status_code=409,
                detail="Stock disponible insuficiente para reservar",
            )

        reserva = Reserva(
            mantenimiento_preventivo_id=preventivo.id,
            codigo_repuesto=repuesto.codigo,
            cantidad=datos.cantidad,
            motivo=motivo,
            estado="activa",
        )

        # Reservar unidades sin descontar el stock físico.
        repuesto.stock_reservado += datos.cantidad

        session.add(reserva)
        session.add(repuesto)

        # Obtener el ID antes de registrar el movimiento.
        session.flush()

        session.add(
            MovimientoStock(
                codigo_repuesto=repuesto.codigo,
                tipo="reserva",
                cantidad=datos.cantidad,
                referencia=f"reserva:{reserva.id}",
                usuario_id=usuario.id,
            )
        )

        # Capturar el stock de esta operación mientras el repuesto sigue bloqueado.
        stock_disponible = repuesto.stock_disponible
        umbral_minimo = repuesto.umbral_minimo
        codigo_repuesto = repuesto.codigo
        nombre_repuesto = repuesto.nombre
        resultado = {
            "id": reserva.id,
            "mantenimientoPreventivoId": reserva.mantenimiento_preventivo_id,
            "codigoRepuesto": codigo_repuesto,
            "cantidad": reserva.cantidad,
            "motivo": reserva.motivo,
            "estado": reserva.estado,
            "stockFisico": repuesto.stock_fisico,
            "stockReservado": repuesto.stock_reservado,
            "stockDisponible": stock_disponible,
            "alertaUmbral": stock_disponible <= umbral_minimo,
        }
        session.commit()

    except (HTTPException, ConflictoPreventivo, PreventivoNoEncontrado):
        session.rollback()
        raise

    except Exception:
        session.rollback()
        logger.exception("Error al crear reserva")
        raise HTTPException(
            status_code=500,
            detail="No se pudo crear la reserva",
        )

    try:
        notificar_alerta_umbral(
            session,
            codigo=codigo_repuesto,
            nombre=nombre_repuesto,
            stock_disponible=stock_disponible,
            umbral_minimo=umbral_minimo,
        )
    except Exception:
        logger.exception("No se pudo generar la alerta de umbral para %s", codigo_repuesto)
        session.rollback()

    return resultado


# ============================================================
# RN-05: LIBERAR RESERVA CON AUTORIZACIÓN DEL ENCARGADO
# ============================================================

@router.post("/{reserva_id}/liberar")
def liberar_reserva(
    reserva_id: int,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles(RolUsuario.ENCARGADO)
    ),
):
    try:
        # Bloquear la reserva para evitar liberaciones simultáneas.
        reserva = session.exec(
            select(Reserva)
            .where(Reserva.id == reserva_id)
            .with_for_update()
        ).first()

        if reserva is None:
            raise HTTPException(
                status_code=404,
                detail="La reserva no existe",
            )

        if reserva.estado != "activa":
            raise HTTPException(
                status_code=409,
                detail="La reserva ya no está activa",
            )

        # Bloquear el repuesto antes de modificar su stock.
        repuesto = session.exec(
            select(Repuesto)
            .where(Repuesto.codigo == reserva.codigo_repuesto)
            .with_for_update()
        ).first()

        if repuesto is None:
            raise HTTPException(
                status_code=404,
                detail="El repuesto no existe",
            )

        if repuesto.stock_reservado < reserva.cantidad:
            raise HTTPException(
                status_code=409,
                detail="Inconsistencia en el stock reservado",
            )

        # Liberar unidades reservadas.
        # El stock físico permanece sin cambios.
        repuesto.stock_reservado -= reserva.cantidad

        # Registrar la autorización.
        reserva.estado = "liberada"
        reserva.autorizada_por = usuario.id

        session.add(reserva)
        session.add(repuesto)

        # Registrar movimiento para trazabilidad.
        session.add(
            MovimientoStock(
                codigo_repuesto=repuesto.codigo,
                tipo="liberacion_reserva",
                cantidad=reserva.cantidad,
                referencia=f"reserva:{reserva.id}",
                usuario_id=usuario.id,
            )
        )

        # Confirmar liberación y movimiento juntos.
        session.commit()

        session.refresh(reserva)
        session.refresh(repuesto)

        # RN-05: notificar la liberación y su posible impacto.
        # Si falla la notificación, no se revierte la liberación.
        try:
            notificaciones = preparar_notificaciones_liberacion(
                session,
                reserva,
                usuario,
            )

            for notificacion in notificaciones:
                logger.warning(
                    "NOTIFICACION RESERVA | "
                    "Destinatario=%s | Asunto=%s | Mensaje=%s",
                    notificacion["destinatario"],
                    notificacion["asunto"],
                    notificacion["mensaje"],
                )

        except Exception:
            logger.exception(
                "No se pudieron preparar las notificaciones "
                "de la reserva %s",
                reserva.id,
            )
            session.rollback()
            notificaciones = []

        return {
            "reservaId": reserva.id,
            "estado": reserva.estado,
            "autorizadaPor": usuario.id,
            "codigoRepuesto": repuesto.codigo,
            "cantidadLiberada": reserva.cantidad,
            "stockFisico": repuesto.stock_fisico,
            "stockReservado": repuesto.stock_reservado,
            "stockDisponible": repuesto.stock_disponible,
            "notificaciones": notificaciones,
        }

    except HTTPException:
        session.rollback()
        raise

    except Exception:
        session.rollback()
        logger.exception("Error al liberar reserva")
        raise HTTPException(
            status_code=500,
            detail="No se pudo liberar la reserva",
        )

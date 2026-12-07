
import logging

from sqlmodel import Session

from app.models.mantenimiento import Incidencia, MaquinaRepuesto
from app.services.alertas_stock import generar_alerta_umbral
from app.services.notificaciones_usos import notificar_cambio_parte

from app.repositories.usos import (
    bloquear_reparacion,
    bloquear_repuesto,
    guardar_uso,
)


logger = logging.getLogger(__name__)


class NoEncontrado(Exception):
    pass


class ConflictoUso(Exception):
    pass


class DatosInvalidos(Exception):
    pass


def registrar_uso(
    session: Session,
    reparacion_id: int,
    codigo: str,
    cantidad: int,
    usuario_id: int | None = None
):
    try:
        if cantidad < 1:
            raise DatosInvalidos(
                "La cantidad debe ser mayor que cero"
            )

        datos_reparacion = bloquear_reparacion(
            session,
            reparacion_id
        )

        if datos_reparacion is None:
            raise NoEncontrado("La reparación no existe")

        if datos_reparacion.estado != "en_reparacion":
            raise ConflictoUso(
                "La reparación no admite registrar consumos"
            )

        # Bloquear el repuesto para evitar consumos simultáneos.
        repuesto = bloquear_repuesto(session, codigo)

        if repuesto is None:
            raise NoEncontrado("El repuesto no existe")

        # Verificar que el repuesto pertenezca a la máquina.
        incidencia = session.get(
            Incidencia,
            datos_reparacion.incidencia_id
        )

        if incidencia is None:
            raise NoEncontrado("La incidencia no existe")

        asociacion = session.get(
            MaquinaRepuesto,
            (incidencia.codigo_maquina, codigo)
        )

        if asociacion is None:
            raise DatosInvalidos(
                "El repuesto no está asociado a la máquina"
            )
        
        # RN-01 y RN-05: proteger las unidades reservadas.
        if cantidad > repuesto.stock_disponible:
            raise ConflictoUso("Stock disponible insuficiente")

        # RN-01: descontar el stock físico.
        repuesto.stock_fisico -= cantidad

        # LD-05: registrar uso, movimiento y usuario responsable.
        uso = guardar_uso(
            session,
            reparacion_id,
            codigo,
            cantidad,
            usuario_id
        )

        # Capturar los datos antes de liberar los bloqueos.
        uso_id = uso.id
        codigo_repuesto = repuesto.codigo
        stock_fisico = repuesto.stock_fisico
        stock_disponible = repuesto.stock_disponible
        alerta_umbral = (
            stock_disponible <= repuesto.umbral_minimo
        )

        # Confirmar el descuento y los registros juntos.
        session.commit()

    except Exception:
        session.rollback()
        raise

    # RN-02: generar alerta de umbral mínimo.
    # Un fallo en la notificación no revierte el consumo.
    try:
        session.refresh(repuesto)
        generar_alerta_umbral(session, repuesto)

    except Exception:
        logger.exception(
            "No se pudo generar la alerta de umbral para %s",
            codigo_repuesto
        )
        session.rollback()

    # LD-05 - RN-09: notificar el cambio de parte.
    try:
        notificar_cambio_parte(
            session,
            uso_id=uso_id,
            reparacion_id=reparacion_id,
            codigo_repuesto=codigo_repuesto,
            cantidad=cantidad,
            usuario_id=usuario_id,
            stock_disponible=stock_disponible
        )

    except Exception:
        logger.exception(
            "No se pudo notificar el cambio de parte %s",
            uso_id
        )
        session.rollback()

    return {
        "reparacionId": reparacion_id,
        "codigoRepuesto": codigo_repuesto,
        "cantidad": cantidad,
        "stockFisico": stock_fisico,
        "stockDisponible": stock_disponible,
        "alertaUmbral": alerta_umbral,
    }

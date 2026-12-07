
from sqlmodel import Session, select

from app.models.mantenimiento import (
    Incidencia,
    Reparacion,
    MantenimientoPreventivo,
)

from app.models.usuario import Usuario, RolUsuario
from app.services.notificaciones import obtener_notificador


# RN-09: Cambio de parte correctivo.
def notificar_cambio_parte(
    session: Session,
    *,
    uso_id: int,
    reparacion_id: int,
    codigo_repuesto: str,
    cantidad: int,
    usuario_id: int | None,
    stock_disponible: int
) -> list[dict]:

    reparacion = session.get(
        Reparacion,
        reparacion_id
    )

    if reparacion is None:
        raise ValueError("La reparación no existe")

    incidencia = session.get(
        Incidencia,
        reparacion.incidencia_id
    )

    if incidencia is None:
        raise ValueError("La incidencia no existe")

    destinatarios = session.exec(
        select(Usuario).where(
            Usuario.activo == True,
            Usuario.rol == RolUsuario.ENCARGADO
        )
    ).all()

    notificador = obtener_notificador()
    notificaciones = []

    referencia = f"USO-{uso_id}"

    codigo_incidencia = (
        incidencia.codigo or f"INC-{incidencia.id}"
    )

    for usuario in destinatarios:

        notificacion = notificador.enviar(
            tipo="cambio_parte",
            destinatario=usuario.email,
            asunto="Cambio de parte registrado",
            mensaje=(
                f"Se registró un cambio de parte. "
                f"Uso: {uso_id}. "
                f"Incidencia: {codigo_incidencia}. "
                f"Reparación: {reparacion_id}. "
                f"Máquina: {incidencia.codigo_maquina}. "
                f"Repuesto: {codigo_repuesto}. "
                f"Cantidad utilizada: {cantidad}. "
                f"Usuario responsable: {usuario_id}. "
                f"Stock disponible: {stock_disponible}."
            ),
            referencia=referencia
        )

        notificaciones.append(notificacion)

    return notificaciones


# RN-09: Cambio de parte preventivo.
def notificar_cambio_parte_preventivo(
    session: Session,
    *,
    uso_id: int,
    preventivo_id: int,
    reserva_id: int,
    codigo_repuesto: str,
    cantidad: int,
    usuario_id: int | None,
    stock_disponible: int
) -> list[dict]:

    preventivo = session.get(
        MantenimientoPreventivo,
        preventivo_id
    )

    if preventivo is None:
        raise ValueError(
            "El mantenimiento preventivo no existe"
        )

    destinatarios = session.exec(
        select(Usuario).where(
            Usuario.activo == True,
            Usuario.rol == RolUsuario.ENCARGADO
        )
    ).all()

    notificador = obtener_notificador()
    notificaciones = []

    referencia = f"USO-{uso_id}"

    for usuario in destinatarios:

        notificacion = notificador.enviar(
            tipo="cambio_parte",
            destinatario=usuario.email,
            asunto="Cambio de parte preventivo registrado",
            mensaje=(
                f"Se registró un cambio de parte preventivo. "
                f"Uso: {uso_id}. "
                f"Mantenimiento preventivo: {preventivo_id}. "
                f"Reserva: {reserva_id}. "
                f"Máquina: {preventivo.codigo_maquina}. "
                f"Repuesto: {codigo_repuesto}. "
                f"Cantidad utilizada: {cantidad}. "
                f"Usuario responsable: {usuario_id}. "
                f"Stock disponible: {stock_disponible}."
            ),
            referencia=referencia
        )

        notificaciones.append(notificacion)

    return notificaciones


import logging

from sqlmodel import Session, select

from app.models.mantenimiento import Incidencia, InformeResolucion
from app.models.usuario import Usuario, RolUsuario
from app.services.notificaciones import obtener_notificador


logger = logging.getLogger(__name__)


def notificar_incidencia_reportada(
    session: Session,
    incidencia: Incidencia
) -> list[dict]:

    destinatarios = session.exec(
        select(Usuario).where(
            Usuario.activo == True,
            Usuario.rol.in_([
                RolUsuario.MANTENIMIENTO,
                RolUsuario.ENCARGADO
            ])
        )
    ).all()

    notificador = obtener_notificador()
    notificaciones = []

    referencia = incidencia.codigo or f"INC-{incidencia.id}"

    for usuario in destinatarios:

        notificacion = notificador.enviar(
            tipo="incidencia_reportada",
            destinatario=usuario.email,
            asunto="Nueva incidencia reportada",
            mensaje=(
                f"Se reportó la incidencia {referencia}. "
                f"Máquina: {incidencia.codigo_maquina}. "
                f"Descripción: {incidencia.descripcion}. "
                f"Turno: {incidencia.turno}. "
                f"Usuario reportante: "
                f"{incidencia.usuario_reportante_id}."
            ),
            referencia=referencia
        )

        notificaciones.append(notificacion)

    return notificaciones


def notificar_informe_resolucion(
    session: Session,
    incidencia: Incidencia,
    informe: InformeResolucion
) -> list[dict]:

    usuarios = session.exec(
        select(Usuario).where(
            Usuario.activo == True
        )
    ).all()

    destinatarios = [
        usuario
        for usuario in usuarios
        if (
            usuario.rol == RolUsuario.ENCARGADO
            or usuario.id == incidencia.usuario_reportante_id
        )
    ]

    notificador = obtener_notificador()
    notificaciones = []

    referencia = incidencia.codigo or f"INC-{incidencia.id}"

    for usuario in destinatarios:

        notificacion = notificador.enviar(
            tipo="informe_resolucion",
            destinatario=usuario.email,
            asunto="Informe de resolución de incidencia",
            mensaje=(
                f"Se resolvió la incidencia {referencia}. "
                f"Máquina: {incidencia.codigo_maquina}. "
                f"Informe: {informe.id}. "
                f"Reparación: {informe.reparacion_id}. "
                f"Solución aplicada: {informe.descripcion}. "
                f"Usuario responsable: {informe.usuario_id}. "
                f"Fecha de resolución: {informe.fecha_hora}."
            ),
            referencia=referencia
        )

        notificaciones.append(notificacion)

    return notificaciones

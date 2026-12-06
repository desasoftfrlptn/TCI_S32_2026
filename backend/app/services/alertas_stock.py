
import logging

from sqlmodel import Session, select

from app.models.stock import Repuesto
from app.models.usuario import Usuario, RolUsuario


logger = logging.getLogger(__name__)


def generar_alerta_umbral(
    session: Session,
    repuesto: Repuesto,
) -> list[dict]:
    return notificar_alerta_umbral(
        session,
        codigo=repuesto.codigo,
        nombre=repuesto.nombre,
        stock_disponible=repuesto.stock_disponible,
        umbral_minimo=repuesto.umbral_minimo,
    )


def notificar_alerta_umbral(
    session: Session,
    *,
    codigo: str,
    nombre: str,
    stock_disponible: int,
    umbral_minimo: int,
) -> list[dict]:
    """
    RN-02: Detectar stock bajo umbral.
    RN-09: Simular la notificacion a los encargados.
    """

    if stock_disponible > umbral_minimo:
        return []

    destinatarios = session.exec(
        select(Usuario).where(
            Usuario.activo == True,
            Usuario.rol == RolUsuario.ENCARGADO,
        )
    ).all()

    alertas = []

    for usuario in destinatarios:
        alerta = {
            "tipo": "umbral_minimo",
            "codigoRepuesto": codigo,
            "nombreRepuesto": nombre,
            "stockDisponible": stock_disponible,
            "umbralMinimo": umbral_minimo,
            "destinatario": usuario.email,
            "mensaje": (
                f"El repuesto {codigo} "
                f"({nombre}) alcanzo su umbral minimo. "
                f"Stock disponible: {stock_disponible}. "
                f"Umbral: {umbral_minimo}."
            ),
            "estado": "simulada",
        }

        alertas.append(alerta)

        logger.warning(
            "ALERTA STOCK | Repuesto=%s | Disponible=%s | "
            "Umbral=%s | Destinatario=%s",
            codigo,
            stock_disponible,
            umbral_minimo,
            usuario.email,
        )

    return alertas

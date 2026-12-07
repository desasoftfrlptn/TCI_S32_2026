
import logging
from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4


logger = logging.getLogger(__name__)


# Puerto de notificación
class PuertoNotificacion(Protocol):

    def enviar(
        self,
        *,
        tipo: str,
        destinatario: str,
        asunto: str,
        mensaje: str,
        referencia: str,
    ) -> dict:
        ...


# Adaptador falso de correo electrónico
class AdaptadorNotificacionFalso:

    def enviar(
        self,
        *,
        tipo: str,
        destinatario: str,
        asunto: str,
        mensaje: str,
        referencia: str,
    ) -> dict:

        notificacion = {
            "id": str(uuid4()),
            "tipo": tipo,
            "destinatario": destinatario,
            "asunto": asunto,
            "mensaje": mensaje,
            "referencia": referencia,
            "fecha": datetime.now(timezone.utc).isoformat(),
            "estado": "simulada",
        }

        logger.warning(
            "NOTIFICACION RN-09 | %s",
            notificacion,
        )

        return notificacion


# Adaptador utilizado por defecto
def obtener_notificador() -> PuertoNotificacion:
    return AdaptadorNotificacionFalso()

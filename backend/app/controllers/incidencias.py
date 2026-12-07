
import logging

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session, select

from app.auth_dependencies import (
    obtener_usuario_actual,
    requiere_roles
)

from app.database import get_session

from app.models.mantenimiento import (
    Incidencia,
    Maquina,
    Reparacion,
    InformeResolucion
)

from app.models.usuario import RolUsuario, Usuario

from app.services.notificaciones_incidencias import (
    notificar_incidencia_reportada,
    notificar_informe_resolucion
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/incidencias",
    tags=["Incidencias"]
)


class IncidenciaCrear(BaseModel):

    codigo_maquina: str = Field(min_length=1)
    descripcion: str = Field(min_length=5)
    turno: str

    @field_validator("codigo_maquina", "descripcion")
    @classmethod
    def validar_texto(cls, valor: str) -> str:

        valor = valor.strip()

        if not valor:
            raise ValueError("El campo no puede estar vacío")

        return valor

    @field_validator("turno")
    @classmethod
    def validar_turno(cls, valor: str) -> str:

        valor = valor.strip().lower()

        if valor not in ["mañana", "tarde", "noche"]:
            raise ValueError(
                "El turno debe ser mañana, tarde o noche"
            )

        return valor


class IncidenciaActualizarEstado(BaseModel):

    estado: str
    informe_resolucion: str | None = None


@router.get("/")
def listar_incidencias(
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(obtener_usuario_actual)
):

    consulta = select(Incidencia)

    if usuario.rol == RolUsuario.OPERARIO:

        consulta = consulta.where(
            Incidencia.usuario_reportante_id == usuario.id
        )

    return session.exec(consulta).all()


@router.post("/", status_code=201)
def crear_incidencia(
    datos: IncidenciaCrear,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles(RolUsuario.OPERARIO)
    )
):

    maquina = session.get(
        Maquina,
        datos.codigo_maquina
    )

    if maquina is None:
        raise HTTPException(
            status_code=404,
            detail="La máquina indicada no existe"
        )

    nueva_incidencia = Incidencia(
        codigo_maquina=datos.codigo_maquina,
        descripcion=datos.descripcion,
        turno=datos.turno,
        usuario_reportante_id=usuario.id
    )

    session.add(nueva_incidencia)
    session.commit()
    session.refresh(nueva_incidencia)

    incidencia_id = nueva_incidencia.id

    # RN-09: Notificación de incidencia reportada.
    try:

        notificar_incidencia_reportada(
            session,
            nueva_incidencia
        )

    except Exception:

        session.rollback()

        logger.exception(
            "No se pudo notificar la incidencia %s",
            incidencia_id
        )

        session.refresh(nueva_incidencia)

    return nueva_incidencia


@router.get("/{incidencia_id}")
def obtener_incidencia(
    incidencia_id: int,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(obtener_usuario_actual)
):

    incidencia = session.get(
        Incidencia,
        incidencia_id
    )

    if incidencia is None:
        raise HTTPException(
            status_code=404,
            detail="La incidencia no existe"
        )

    if (
        usuario.rol == RolUsuario.OPERARIO
        and incidencia.usuario_reportante_id != usuario.id
    ):
        raise HTTPException(
            status_code=403,
            detail="No tenés permiso para consultar esta incidencia"
        )

    return incidencia


@router.get("/{incidencia_id}/informe")
def obtener_informe_resolucion(
    incidencia_id: int,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(obtener_usuario_actual)
):

    incidencia = session.get(
        Incidencia,
        incidencia_id
    )

    if incidencia is None:
        raise HTTPException(
            status_code=404,
            detail="La incidencia no existe"
        )

    if (
        usuario.rol == RolUsuario.OPERARIO
        and incidencia.usuario_reportante_id != usuario.id
    ):
        raise HTTPException(
            status_code=403,
            detail="No tenés permiso para consultar este informe"
        )

    informe = session.exec(
        select(InformeResolucion)
        .join(
            Reparacion,
            InformeResolucion.reparacion_id == Reparacion.id
        )
        .where(
            Reparacion.incidencia_id == incidencia_id
        )
    ).first()

    if informe is None:
        raise HTTPException(
            status_code=404,
            detail="La incidencia no tiene informe de resolución"
        )

    return informe


@router.patch("/{incidencia_id}/estado")
def actualizar_estado_incidencia(
    incidencia_id: int,
    datos: IncidenciaActualizarEstado,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles(RolUsuario.MANTENIMIENTO)
    )
):

    incidencia = session.exec(
        select(Incidencia)
        .where(Incidencia.id == incidencia_id)
        .with_for_update()
    ).first()

    if incidencia is None:
        raise HTTPException(
            status_code=404,
            detail="La incidencia no existe"
        )

    estados_validos = [
        "reportada",
        "en_reparacion",
        "resuelta"
    ]

    if datos.estado not in estados_validos:
        raise HTTPException(
            status_code=400,
            detail="Estado de incidencia no válido"
        )

    if (
        incidencia.estado != "en_reparacion"
        or datos.estado != "resuelta"
    ):
        raise HTTPException(
            status_code=409,
            detail="Solo se pueden finalizar incidencias en reparación"
        )

    reparacion = session.exec(
        select(Reparacion)
        .where(
            Reparacion.incidencia_id == incidencia_id
        )
        .with_for_update()
    ).first()

    if (
        reparacion is None
        or reparacion.estado != "en_reparacion"
    ):
        raise HTTPException(
            status_code=409,
            detail="No existe una reparación activa para esta incidencia"
        )

    descripcion_informe = (
        datos.informe_resolucion or ""
    ).strip()

    if len(descripcion_informe) < 5:
        raise HTTPException(
            status_code=422,
            detail=(
                "El informe de resolución debe contener "
                "al menos 5 caracteres"
            )
        )

    # LD-05: Persistencia del informe de resolución.
    fecha_resolucion = datetime.now(timezone.utc)

    informe = InformeResolucion(
        reparacion_id=reparacion.id,
        usuario_id=usuario.id,
        descripcion=descripcion_informe,
        fecha_hora=fecha_resolucion
    )

    session.add(informe)

    # Cerrar la reparación.
    reparacion.estado = "cerrada"

    session.add(reparacion)

    # Resolver la incidencia.
    incidencia.fecha_cierre = fecha_resolucion
    incidencia.estado = datos.estado

    session.add(incidencia)

    # Guardar todas las operaciones en una transacción.
    session.commit()

    session.refresh(incidencia)
    session.refresh(informe)

    # RN-09: Notificar después de persistir el informe.
    try:

        notificar_informe_resolucion(
            session,
            incidencia,
            informe
        )

    except Exception:

        session.rollback()

        logger.exception(
            "No se pudo notificar la resolución de la incidencia %s",
            incidencia_id
        )

        session.refresh(incidencia)

    return incidencia

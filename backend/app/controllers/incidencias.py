
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session, select
from datetime import datetime, timezone

from app.auth_dependencies import (
    obtener_usuario_actual,
    requiere_roles,
)
from app.database import get_session
from app.models.mantenimiento import Incidencia, Maquina , Reparacion,  MaquinaRepuesto, IncidenciaRepuesto
from app.models.usuario import RolUsuario, Usuario


router = APIRouter(
    prefix="/api/incidencias",
    tags=["Incidencias"]
)


# --------------------------------------------------
# MODELOS DE ENTRADA
# --------------------------------------------------

class IncidenciaCrear(BaseModel):
    codigo_maquina: str = Field(min_length=1)
    descripcion: str = Field(min_length=5)
    turno: str
    codigos_repuestos: list[str] = Field(default_factory=list)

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


# --------------------------------------------------
# CONSULTAR INCIDENCIAS
# --------------------------------------------------

@router.get("/")
def listar_incidencias(
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(obtener_usuario_actual)
):
    consulta = select(Incidencia)

    # Los operarios solamente ven sus incidencias.
    # Los demás roles pueden consultar todas.
    if usuario.rol == RolUsuario.OPERARIO:
        consulta = consulta.where(
            Incidencia.usuario_reportante_id == usuario.id
        )

    incidencias =session.exec(consulta).all()
    
    return [
        datos_incidencia(session, incidencia)
        for incidencia in incidencias
    ]


# Incorporar los repuestos asociados a la respuesta.
def datos_incidencia(session: Session, incidencia: Incidencia):
    codigos = session.exec(
        select(IncidenciaRepuesto.codigo_repuesto).where(
            IncidenciaRepuesto.incidencia_id == incidencia.id
        )
    ).all()

    return {
        **incidencia.model_dump(),
        "codigos_repuestos": codigos,
    }
# --------------------------------------------------
# REPORTAR INCIDENCIA - OPERARIO
# --------------------------------------------------

@router.post("/", status_code=201)
def crear_incidencia(
    datos: IncidenciaCrear,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles(RolUsuario.OPERARIO)
    )
):
    # Verificar que la máquina exista
    maquina = session.get(
        Maquina,
        datos.codigo_maquina
    )

    if maquina is None:
        raise HTTPException(
            status_code=404,
            detail="La máquina indicada no existe"
        )

    # Verificar que los repuestos estén asociados a la máquina.
    codigos = list(dict.fromkeys(
        codigo.strip() for codigo in datos.codigos_repuestos
    ))

    for codigo in codigos:
        asociacion = session.get(
            MaquinaRepuesto,
            (datos.codigo_maquina, codigo)
        )

        if asociacion is None:
            raise HTTPException(
                status_code=400,
                detail=f"El repuesto {codigo} no pertenece a la máquina"
            )

    # Registrar automáticamente al usuario autenticado
    nueva_incidencia = Incidencia(
        codigo_maquina=datos.codigo_maquina,
        descripcion=datos.descripcion,
        turno=datos.turno,
        usuario_reportante_id=usuario.id
    )

    session.add(nueva_incidencia)
    session.flush()

    # Registrar los repuestos afectados por la incidencia.
    for codigo in codigos:
        session.add(IncidenciaRepuesto(
            incidencia_id=nueva_incidencia.id,
            codigo_repuesto=codigo,
        ))
    session.commit()
    session.refresh(nueva_incidencia)

    return datos_incidencia(session,nueva_incidencia)


# --------------------------------------------------
# CONSULTAR UNA INCIDENCIA
# --------------------------------------------------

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

    # Un operario no puede consultar incidencias ajenas
    if (
        usuario.rol == RolUsuario.OPERARIO
        and incidencia.usuario_reportante_id != usuario.id
    ):
        raise HTTPException(
            status_code=403,
            detail="No tenés permiso para consultar esta incidencia"
        )

    return datos_incidencia(session, incidencia)


# --------------------------------------------------
# ACTUALIZAR ESTADO - MANTENIMIENTO
# --------------------------------------------------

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
        select(Incidencia).where(Incidencia.id == incidencia_id)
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
    # Comprobar que la incidencia esté en reparación antes de finalizarla.
    if incidencia.estado != "en_reparacion" or datos.estado != "resuelta":
        raise HTTPException(
            status_code=409,
            detail="Solo se pueden finalizar incidencias en reparación"
        )
    # Buscar y bloquear la reparación asociada a la incidencia.
    reparacion = session.exec(
        select(Reparacion)
        .where(Reparacion.incidencia_id == incidencia_id)
        .with_for_update()
    ).first()

    # Comprobar que exista una reparación en curso.
    if reparacion is None or reparacion.estado != "en_reparacion":
        raise HTTPException(
            status_code=409,
            detail="No existe una reparación activa para esta incidencia"
        )

    # Finalizar la reparación asociada.
    reparacion.estado = "cerrada"
    session.add(reparacion)

    # Registrar la fecha de cierre de la incidencia.
    incidencia.fecha_cierre = datetime.now(timezone.utc)

    incidencia.estado = datos.estado

    session.add(incidencia)
    session.commit()
    session.refresh(incidencia)

    return datos_incidencia(session, incidencia)


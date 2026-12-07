import logging

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.datastructures import UploadFile
from pydantic import BaseModel, Field, field_validator, ValidationError
from sqlmodel import Session, select

from app.auth_dependencies import (
    obtener_usuario_actual,
    requiere_roles,
)

from app.database import get_session

from app.models.mantenimiento import (
    Incidencia,
    Maquina,
    Reparacion,
    InformeResolucion,
    MaquinaRepuesto,
    IncidenciaRepuesto,
)

from app.models.usuario import RolUsuario, Usuario

from app.services.fotografias import (
    guardar_fotografias,
    eliminar_fotografias,
    DIRECTORIO_FOTOS,
)

from app.services.notificaciones_incidencias import (
    notificar_incidencia_reportada,
    notificar_informe_resolucion,
)


logger = logging.getLogger(__name__)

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
    informe_resolucion: str | None = None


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
async def crear_incidencia(
    request: Request,
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles(RolUsuario.OPERARIO)
    )
):

    fotos = []
    formulario = None
    nombres_fotos = []

    try:

        # Identificar el tipo de solicitud.
        tipo = request.headers.get("content-type", "")

        # Recibir datos y fotografías mediante formulario.
        if tipo.startswith("multipart/form-data"):

            formulario = await request.form(max_files=3)

            datos = IncidenciaCrear(
                codigo_maquina=formulario.get("codigo_maquina"),
                descripcion=formulario.get("descripcion"),
                turno=formulario.get("turno"),
                codigos_repuestos=formulario.getlist("codigos_repuestos")
            )

            fotos = formulario.getlist("fotos")

            if any(
                not isinstance(foto, UploadFile)
                for foto in fotos
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Las fotografías deben ser archivos"
                )

        # Mantener compatibilidad con solicitudes JSON.
        else:

            datos = IncidenciaCrear.model_validate(
                await request.json()
            )

        # Verificar que la máquina exista.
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

        # LD-05: Validar y almacenar las fotografías.
        nombres_fotos = guardar_fotografias(fotos)

        # Registrar automáticamente al usuario autenticado.
        nueva_incidencia = Incidencia(
            codigo_maquina=datos.codigo_maquina,
            descripcion=datos.descripcion,
            turno=datos.turno,
            usuario_reportante_id=usuario.id,
            fotos=nombres_fotos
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

    except (ValidationError, ValueError):

        session.rollback()
        eliminar_fotografias(nombres_fotos)

        raise HTTPException(
            status_code=422,
            detail="Los datos de la incidencia no son válidos"
        )

    except Exception:

        session.rollback()
        eliminar_fotografias(nombres_fotos)

        raise

    finally:

        # Cerrar los archivos temporales recibidos.
        if formulario is not None:
            await formulario.close()

    session.refresh(nueva_incidencia)

    incidencia_id = nueva_incidencia.id

    # RN-09: Notificar después de guardar la incidencia.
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

    return datos_incidencia(session, nueva_incidencia)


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

    # Un operario no puede consultar incidencias ajenas.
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
# CONSULTAR FOTOGRAFÍA DE UNA INCIDENCIA
# --------------------------------------------------

@router.get("/{incidencia_id}/fotos/{nombre}")
def obtener_fotografia(
    incidencia_id: int,
    nombre: str,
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

    # Un operario no puede consultar fotografías ajenas.
    if (
        usuario.rol == RolUsuario.OPERARIO
        and incidencia.usuario_reportante_id != usuario.id
    ):
        raise HTTPException(
            status_code=403,
            detail="No tenés permiso para consultar esta fotografía"
        )

    # Verificar que la fotografía pertenezca a la incidencia.
    if nombre not in incidencia.fotos:
        raise HTTPException(
            status_code=404,
            detail="La fotografía no existe"
        )

    ruta = DIRECTORIO_FOTOS / nombre

    # Verificar que el archivo exista y esté dentro
    # del directorio autorizado.
    if (
        ruta.resolve().parent != DIRECTORIO_FOTOS.resolve()
        or not ruta.is_file()
    ):
        raise HTTPException(
            status_code=404,
            detail="La fotografía no está disponible"
        )

    return FileResponse(ruta)


# --------------------------------------------------
# CONSULTAR INFORME DE RESOLUCIÓN
# --------------------------------------------------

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

    # Validar la transición de estado.
    if (
        incidencia.estado != "en_reparacion"
        or datos.estado != "resuelta"
    ):
        raise HTTPException(
            status_code=409,
            detail="Solo se pueden finalizar incidencias en reparación"
        )

    # Buscar y bloquear la reparación asociada.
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

    # Validar el informe obligatorio.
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

    return datos_incidencia(session, incidencia)


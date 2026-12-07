
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path
from sqlmodel import Session

from app.auth_dependencies import requiere_roles
from app.database import get_session
from app.models.usuario import RolUsuario, Usuario
from app.repositories.preventivos import listar_maquinas

from app.schemas.preventivos import (
    ConsumoReservaResponse,
    EstadoPreventivo,
    MaquinaPreventivoResponse,
    PlanificarPreventivoRequest,
    PreventivoResponse,
    ReservaPreventivoResponse,
    UtilizarReservaRequest,
)

from app.services import preventivos as servicio


consulta = Depends(
    requiere_roles(
        RolUsuario.ENCARGADO,
        RolUsuario.MANTENIMIENTO
    )
)

encargado = Depends(
    requiere_roles(RolUsuario.ENCARGADO)
)

tecnico = Depends(
    requiere_roles(RolUsuario.MANTENIMIENTO)
)

Sesion = Annotated[Session, Depends(get_session)]
IdPositivo = Annotated[int, Path(gt=0)]


router = APIRouter(
    prefix="/api/mantenimientos-preventivos",
    tags=["Mantenimientos preventivos"],
    responses={
        401: {"description": "Autenticación requerida"},
        403: {"description": "Rol no autorizado"},
    },
)

no_encontrado = {
    404: {"description": "Recurso inexistente"}
}

conflicto = {
    **no_encontrado,
    409: {"description": "Conflicto de estado o stock"},
}


@router.post(
    "",
    status_code=201,
    response_model=PreventivoResponse,
    dependencies=[encargado],
    responses=no_encontrado,
)
def planificar_mantenimiento(
    datos: PlanificarPreventivoRequest,
    session: Sesion
):
    """Planifica un mantenimiento para una máquina existente."""

    return servicio.planificar(session, datos)


@router.get(
    "",
    response_model=list[PreventivoResponse],
    dependencies=[consulta],
)
def listar_mantenimientos(
    session: Sesion,
    estado: EstadoPreventivo | None = None
):
    return servicio.listar(session, estado)


@router.get(
    "/maquinas",
    response_model=list[MaquinaPreventivoResponse],
    dependencies=[consulta],
)
def listar_maquinas_para_planificar(session: Sesion):

    return [
        MaquinaPreventivoResponse(
            codigo=maquina.codigo,
            nombre=maquina.nombre
        )
        for maquina in listar_maquinas(session)
    ]


@router.get(
    "/{preventivo_id}",
    response_model=PreventivoResponse,
    dependencies=[consulta],
    responses=no_encontrado,
)
def obtener_mantenimiento(
    preventivo_id: IdPositivo,
    session: Sesion
):
    return servicio.detalle(session, preventivo_id)


@router.post(
    "/{preventivo_id}/iniciar",
    response_model=PreventivoResponse,
    dependencies=[tecnico],
    responses=conflicto,
)
def iniciar_mantenimiento(
    preventivo_id: IdPositivo,
    session: Sesion
):
    return servicio.cambiar_estado(
        session,
        preventivo_id,
        "en_curso"
    )


@router.post(
    "/{preventivo_id}/finalizar",
    response_model=PreventivoResponse,
    dependencies=[tecnico],
    responses=conflicto,
)
def finalizar_mantenimiento(
    preventivo_id: IdPositivo,
    session: Sesion
):
    """Finaliza un mantenimiento en curso cuando ya no quedan reservas activas."""

    return servicio.cambiar_estado(
        session,
        preventivo_id,
        "finalizado"
    )


@router.get(
    "/{preventivo_id}/reservas",
    response_model=list[ReservaPreventivoResponse],
    dependencies=[consulta],
    responses=no_encontrado,
)
def listar_reservas_del_mantenimiento(
    preventivo_id: IdPositivo,
    session: Sesion
):
    return servicio.reservas(
        session,
        preventivo_id
    )


@router.post(
    "/{preventivo_id}/reservas/{reserva_id}/utilizar",
    status_code=201,
    response_model=ConsumoReservaResponse,
    responses=conflicto,
)
def utilizar_reserva(
    preventivo_id: IdPositivo,
    reserva_id: IdPositivo,
    session: Sesion,
    usuario: Usuario = Depends(
        requiere_roles(RolUsuario.MANTENIMIENTO)
    ),
    datos: Annotated[UtilizarReservaRequest | None, Body()] = None,
):
    """Consume la reserva y registra al usuario responsable."""

    return servicio.utilizar_reserva(
        session,
        preventivo_id,
        reserva_id,
        usuario_id=usuario.id
    )

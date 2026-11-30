from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

TextoRequerido = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
EstadoPreventivo = Literal["planificado", "en_curso", "finalizado"]


class PlanificarPreventivoRequest(BaseModel):
    codigoMaquina: TextoRequerido
    descripcion: TextoRequerido
    fechaProgramada: date


class MaquinaPreventivoResponse(BaseModel):
    codigo: str
    nombre: str


class PreventivoResponse(PlanificarPreventivoRequest):
    id: int
    nombreMaquina: str
    estado: EstadoPreventivo


class ReservaPreventivoResponse(BaseModel):
    id: int
    codigoRepuesto: str
    nombreRepuesto: str
    cantidad: int
    motivo: str
    estado: str


class UtilizarReservaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConsumoReservaResponse(BaseModel):
    usoId: int
    movimientoId: int
    mantenimientoPreventivoId: int
    reservaId: int
    codigoRepuesto: str
    cantidad: int
    estado: Literal["consumida"] = "consumida"
    stockFisico: int
    stockReservado: int
    stockDisponible: int

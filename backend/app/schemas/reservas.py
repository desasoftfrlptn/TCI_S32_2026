from pydantic import BaseModel, Field


class CrearReservaRequest(BaseModel):
    mantenimientoPreventivoId: int = Field(ge=1, strict=True)
    codigoRepuesto: str = Field(min_length=1)
    cantidad: int = Field(ge=1, strict=True)
    motivo: str = Field(min_length=1)


class ReservaCreadaResponse(CrearReservaRequest):
    id: int
    estado: str
    stockFisico: int
    stockReservado: int
    stockDisponible: int
    alertaUmbral: bool

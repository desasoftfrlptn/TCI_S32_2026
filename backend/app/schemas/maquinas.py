from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.models.stock import Ubicacion

TextoRequerido = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")]
TextoOpcional = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\x00]*$")]
CodigoMaquina = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$", max_length=80)
]


class RepuestoNuevo(BaseModel):
    codigo: TextoRequerido
    nombre: TextoRequerido
    descripcion: TextoOpcional | None = None
    umbral_minimo: int = Field(default=0, ge=0, le=2_147_483_647, strict=True)


class AsociacionesActualizar(BaseModel):
    repuestos_existentes: list[TextoRequerido] = Field(default_factory=list)
    repuestos_nuevos: list[RepuestoNuevo] = Field(default_factory=list)


class MaquinaCrear(AsociacionesActualizar):
    codigo: CodigoMaquina
    tag: TextoRequerido = Field(description="TAG que identifica el ejemplar físico")
    nombre: TextoRequerido
    tipo: TextoRequerido
    linea: TextoOpcional | None = None
    area: TextoOpcional | None = None
    estado: TextoOpcional | None = None

    @field_validator("linea", "area", "estado")
    @classmethod
    def normalizar_opcional(cls, valor: str | None) -> str | None:
        return valor or None


class RepuestoAsociadoResponse(BaseModel):
    codigo: str
    nombre: str
    descripcion: str | None
    lote: str | None
    stock_fisico: int
    stock_reservado: int
    stock_disponible: int
    umbral_minimo: int
    ubicacion_codigo: str | None
    ubicacion: Ubicacion | None


from datetime import date, datetime, timezone

from sqlalchemy import CheckConstraint, Column, ForeignKeyConstraint, JSON
from sqlmodel import Field, SQLModel


class Maquina(SQLModel, table=True):
    __tablename__ = "maquinas"

    codigo: str = Field(primary_key=True)
    tag: str
    nombre: str
    tipo: str | None = None
    linea: str | None = None
    area: str | None = None
    estado: str | None = None

# Asociación entre máquinas y repuestos compatibles
class MaquinaRepuesto(SQLModel, table=True):
    __tablename__ = "maquinas_repuestos"

    codigo_maquina: str = Field(
        foreign_key="maquinas.codigo",
        primary_key=True
    )
    codigo_repuesto: str = Field(
        foreign_key="repuestos.codigo",
        primary_key=True
    )

class Incidencia(SQLModel, table=True):
    __tablename__ = "incidencias"

    id: int | None = Field(default=None, primary_key=True)
    codigo: str | None = Field(default=None, unique=True)

    codigo_maquina: str = Field(foreign_key="maquinas.codigo")

    usuario_reportante_id: int | None = Field(
        default=None,
        foreign_key="usuarios.id"
    )

    descripcion: str
    estado: str = "reportada"
    turno: str

    fotos: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False)
    )

    fecha_hora: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    fecha_cierre: datetime | None = Field(default=None)

# Asociación entre incidencias y repuestos afectados
class IncidenciaRepuesto(SQLModel, table=True):
    __tablename__ = "incidencias_repuestos"

    incidencia_id: int = Field(
        foreign_key="incidencias.id",
        primary_key=True
    )
    codigo_repuesto: str = Field(
        foreign_key="repuestos.codigo",
        primary_key=True
    )

class Reparacion(SQLModel, table=True):
    __tablename__ = "reparaciones"

    id: int | None = Field(default=None, primary_key=True)
    incidencia_id: int = Field(foreign_key="incidencias.id")
    estado: str = "en_reparacion"


# LD-05 - RN-09: Informe de resolución.
class InformeResolucion(SQLModel, table=True):
    __tablename__ = "informes_resolucion"

    id: int | None = Field(default=None, primary_key=True)

    reparacion_id: int = Field(
        foreign_key="reparaciones.id",
        unique=True
    )

    usuario_id: int = Field(
        foreign_key="usuarios.id"
    )

    descripcion: str

    fecha_hora: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class MantenimientoPreventivo(SQLModel, table=True):
    __tablename__ = "mantenimientos_preventivos"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('planificado', 'en_curso', 'finalizado')",
            name="ck_preventivos_estado",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    codigo_maquina: str = Field(foreign_key="maquinas.codigo")
    descripcion: str
    fecha_programada: date
    estado: str = "planificado"


class UsoRepuesto(SQLModel, table=True):
    __tablename__ = "usos_repuesto"

    __table_args__ = (
        CheckConstraint(
            "(reparacion_id IS NOT NULL AND mantenimiento_preventivo_id IS NULL AND reserva_id IS NULL) OR "
            "(reparacion_id IS NULL AND mantenimiento_preventivo_id IS NOT NULL AND reserva_id IS NOT NULL)",
            name="ck_usos_repuesto_origen",
        ),
        ForeignKeyConstraint(
            ["reserva_id", "mantenimiento_preventivo_id", "codigo_repuesto"],
            ["reservas.id", "reservas.mantenimiento_preventivo_id", "reservas.codigo_repuesto"],
            name="fk_usos_repuesto_reserva_preventivo",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)

    reparacion_id: int | None = Field(
        default=None,
        foreign_key="reparaciones.id"
    )

    mantenimiento_preventivo_id: int | None = Field(
        default=None,
        foreign_key="mantenimientos_preventivos.id"
    )

    reserva_id: int | None = Field(
        default=None,
        unique=True
    )

    codigo_repuesto: str = Field(
        foreign_key="repuestos.codigo"
    )

    cantidad: int = Field(ge=1)

    # LD-05: Usuario responsable del consumo.
    usuario_id: int | None = Field(
        default=None,
        foreign_key="usuarios.id"
    )

    fecha_hora: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

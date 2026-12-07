
from io import BytesIO
from urllib.parse import quote

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.auth_dependencies import obtener_usuario_actual, requiere_roles
from app.database import get_session
from app.models.mantenimiento import Maquina, MaquinaRepuesto, Incidencia, IncidenciaRepuesto
from app.models.stock import Repuesto

router = APIRouter(prefix="/api/maquinas", tags=["Máquinas"],dependencies=[Depends(obtener_usuario_actual)])

# Datos de los nuevos repuestos
class RepuestoNuevo(BaseModel):
    codigo: str = Field(min_length=1)
    nombre: str = Field(min_length=1)
    descripcion: str | None = None
    umbral_minimo: int = Field(default=0, ge=0)


# Datos para registrar una máquina
class MaquinaCrear(BaseModel):
    codigo: str = Field(min_length=1)
    tag: str = Field(min_length=1)
    nombre: str = Field(min_length=1)
    linea: str | None = None
    area: str | None = None
    estado: str | None = None
    repuestos_existentes: list[str] = Field(default_factory=list)
    repuestos_nuevos: list[RepuestoNuevo] = Field(default_factory=list)


# Datos para actualizar las asociaciones
class AsociacionesActualizar(BaseModel):
    repuestos_existentes: list[str] = Field(default_factory=list)
    repuestos_nuevos: list[RepuestoNuevo] = Field(default_factory=list)

# Listar todas las máquinas existentes
@router.get("", response_model=list[Maquina])
def listar_maquinas(
    session: Session = Depends(get_session),
):
    return session.exec(
        select(Maquina).order_by(Maquina.codigo)
    ).all()



@router.get("/{codigo}", response_model=Maquina)
def obtener_maquina(
    codigo: str,
    session: Session = Depends(get_session),
):
    maquina = session.get(Maquina, codigo)

    if maquina is None:
        raise HTTPException(
            status_code=404,
            detail="La máquina indicada no existe",
        )

    return maquina

# Listar los repuestos asociados a una máquina
@router.get("/{codigo}/repuestos", response_model=list[Repuesto])
def listar_repuestos_maquina(
    codigo: str,
    session: Session = Depends(get_session),
):
    maquina = session.get(Maquina, codigo)

    if maquina is None:
        raise HTTPException(
            status_code=404,
            detail="La máquina indicada no existe",
        )

    return session.exec(
        select(Repuesto)
        .join(
            MaquinaRepuesto,
            MaquinaRepuesto.codigo_repuesto == Repuesto.codigo
        )
        .where(MaquinaRepuesto.codigo_maquina == codigo)
        .order_by(Repuesto.codigo)
    ).all()

@router.get("/{codigo}/qr")
def generar_qr_maquina(
    codigo: str,
    base_url: str = Query(
        ...,
        description="URL del frontend de PharmaPlant CORE",
    ),
    session: Session = Depends(get_session),
):
    maquina = session.get(Maquina, codigo)

    if maquina is None:
        raise HTTPException(
            status_code=404,
            detail="La máquina indicada no existe",
        )

    # El QR contiene la dirección de la ficha de la máquina.
    url_maquina = (
        f"{base_url.rstrip('/')}/maquinas/"
        f"{quote(maquina.codigo, safe='')}"
    )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )

    qr.add_data(url_maquina)
    qr.make(fit=True)

    imagen = qr.make_image(
        fill_color="black",
        back_color="white",
    )

    buffer = BytesIO()
    imagen.save(buffer, format="PNG")
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="image/png",
        headers={
            "Content-Disposition": (
                f'inline; filename="qr-maquina-{codigo}.png"'
            )
        },
    )

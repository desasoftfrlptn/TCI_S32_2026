from io import BytesIO
from urllib.parse import quote

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import HttpUrl
from sqlmodel import Session, select

from app.auth_dependencies import obtener_usuario_actual, requiere_roles
from app.database import get_session
from app.models.mantenimiento import Maquina
from app.models.usuario import RolUsuario
from app.repositories import maquinas as repo
from app.schemas.maquinas import AsociacionesActualizar, MaquinaCrear, RepuestoAsociadoResponse
from app.services import maquinas as servicio

router = APIRouter(prefix="/api/maquinas", tags=["Máquinas"], dependencies=[Depends(obtener_usuario_actual)])
encargado = Depends(requiere_roles(RolUsuario.ENCARGADO))
respuestas_escritura = {
    401: {"description": "Autenticación requerida"},
    403: {"description": "Operación exclusiva del rol Encargado"},
    404: {"description": "Máquina o repuesto del catálogo inexistente"},
    409: {"description": "Código de máquina o repuesto duplicado"},
}


@router.get("", response_model=list[Maquina])
def listar_maquinas(session: Session = Depends(get_session)):
    return session.exec(select(Maquina).order_by(Maquina.codigo)).all()


@router.post("", status_code=201, response_model=Maquina, dependencies=[encargado], responses=respuestas_escritura)
def registrar_maquina(datos: MaquinaCrear, session: Session = Depends(get_session)):
    """Registra un ejemplar y su lista explícita de repuestos compatibles."""
    try:
        return servicio.registrar(session, datos)
    except servicio.CatalogoNoEncontrado as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except servicio.ConflictoCatalogo as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/{codigo}", response_model=Maquina)
def obtener_maquina(codigo: str, session: Session = Depends(get_session)):
    maquina = session.get(Maquina, codigo)
    if maquina is None:
        raise HTTPException(status_code=404, detail="La máquina indicada no existe")
    return maquina


@router.get("/{codigo}/repuestos", response_model=list[RepuestoAsociadoResponse])
def listar_repuestos_maquina(codigo: str, session: Session = Depends(get_session)):
    """Lista compatibilidades con stock y ubicación vigentes del catálogo."""
    obtener_maquina(codigo, session)
    return [
        RepuestoAsociadoResponse(
            **repuesto.model_dump(),
            stock_disponible=repuesto.stock_disponible,
            ubicacion=ubicacion,
        )
        for repuesto, ubicacion in repo.listar_repuestos_asociados(session, codigo)
    ]


@router.put(
    "/{codigo}/repuestos", status_code=204, response_class=Response,
    dependencies=[encargado], responses=respuestas_escritura,
)
def agregar_repuestos_maquina(
    codigo: str, datos: AsociacionesActualizar, session: Session = Depends(get_session),
):
    """Añade compatibilidades a un ejemplar existente y conserva sus vínculos."""
    try:
        servicio.agregar_asociaciones(session, codigo, datos)
    except servicio.CatalogoNoEncontrado as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except servicio.ConflictoCatalogo as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get(
    "/{codigo}/qr", response_class=Response,
    responses={200: {"description": "Imagen QR de la ficha", "content": {"image/png": {}}}},
)
def generar_qr_maquina(
    codigo: str,
    base_url: HttpUrl = Query(..., description="URL del frontend de PharmaPlant CORE"),
    session: Session = Depends(get_session),
):
    maquina = obtener_maquina(codigo, session)
    if any(valor is not None for valor in (base_url.username, base_url.password, base_url.query, base_url.fragment)):
        raise HTTPException(
            status_code=422,
            detail="La URL del frontend no puede incluir credenciales, consulta ni fragmento",
        )

    url_maquina = f"{str(base_url).rstrip('/')}/maquinas/{quote(maquina.codigo, safe='')}"
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(url_maquina)
    qr.make(fit=True)
    imagen = qr.make_image(fill_color="black", back_color="white")

    buffer = BytesIO()
    imagen.save(buffer, format="PNG")
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="image/png",
        headers={"Content-Disposition": f"inline; filename*=UTF-8''qr-maquina-{quote(codigo, safe='')}.png"},
    )


from fastapi import APIRouter, Depends, Path, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.services.recepciones import registrar_recepcion_service

from app.models.compras import PedidoCompra, PedidoItem
from app.models.stock import Repuesto
from app.models.usuario import Usuario

from app.auth_dependencies import requiere_roles


router = APIRouter(tags=["Recepciones"])


class UbicacionRequest(BaseModel):
    codigo: str
    descripcion: str | None = None


class RecepcionRequest(BaseModel):
    codigoRepuesto: str
    cantidadRecibida: int = Field(ge=1)
    ubicacion: UbicacionRequest


class RepuestoResponse(BaseModel):
    codigo: str
    nombre: str
    lote: str | None = None
    stockFisico: int
    stockReservado: int
    stockDisponible: int
    umbralMinimo: int


class RecepcionResponse(BaseModel):
    pedidoId: int
    cantidadRecibida: int
    repuesto: RepuestoResponse


@router.post(
    "/pedidos/{pedidoId}/recepciones",
    status_code=201,
    response_model=RecepcionResponse,
)
def registrar_recepcion(
    datos: RecepcionRequest,
    pedidoId: int = Path(ge=1),
    session: Session = Depends(get_session),
    usuario: Usuario = Depends(
        requiere_roles("encargado")
    ),
):
    return registrar_recepcion_service(
        session=session,
        pedido_id=pedidoId,
        codigo_repuesto=datos.codigoRepuesto,
        cantidad_recibida=datos.cantidadRecibida,
        ubicacion_codigo=datos.ubicacion.codigo,
        ubicacion_descripcion=datos.ubicacion.descripcion,
        usuario_id=usuario.id,
    )


@router.get(
    "/pedidos/{pedidoId}",
    dependencies=[Depends(requiere_roles("encargado"))]
)
def obtener_pedido(
    pedidoId: int = Path(ge=1),
    session: Session = Depends(get_session)
):
    pedido = session.get(PedidoCompra, pedidoId)

    if pedido is None:
        raise HTTPException(
            status_code=404,
            detail="El pedido de compra no existe"
        )

    items = session.exec(
        select(PedidoItem).where(
            PedidoItem.pedido_id == pedidoId
        )
    ).all()

    pedido_completo = bool(items) and all(
        item.cantidad_recibida >= item.cantidad_solicitada
        for item in items
    )

    if pedido_completo and pedido.estado != "completado":
        pedido.estado = "completado"
        session.add(pedido)
        session.commit()
        session.refresh(pedido)

    detalle_items = []

    for item in items:
        repuesto = session.get(
            Repuesto,
            item.codigo_repuesto
        )

        detalle_items.append({
            "codigoRepuesto": item.codigo_repuesto,
            "nombre": repuesto.nombre if repuesto else "",
            "cantidadSolicitada": item.cantidad_solicitada,
            "cantidadRecibida": item.cantidad_recibida
        })

    return {
        "id": pedido.id,
        "codigo": pedido.codigo,
        "estado": pedido.estado,
        "items": detalle_items
    }

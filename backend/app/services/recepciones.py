
from fastapi import HTTPException
from sqlmodel import Session, select
from sqlalchemy.exc import SQLAlchemyError

from app.models.compras import PedidoCompra, PedidoItem, Recepcion
from app.models.stock import Repuesto, Ubicacion, MovimientoStock


def registrar_recepcion_service(
    session: Session,
    pedido_id: int,
    codigo_repuesto: str,
    cantidad_recibida: int,
    ubicacion_codigo: str,
    ubicacion_descripcion: str | None = None,
    usuario_id: int | None = None
):
    # Buscar el pedido de compra.
    pedido = session.get(PedidoCompra, pedido_id)

    if pedido is None:
        raise HTTPException(
            status_code=404,
            detail="El id no corresponde a un pedido de compra existente"
        )

    # Buscar y bloquear el ítem del pedido.
    item = session.exec(
        select(PedidoItem).where(
            PedidoItem.pedido_id == pedido_id,
            PedidoItem.codigo_repuesto == codigo_repuesto
        ).with_for_update()
    ).first()

    if item is None:
        raise HTTPException(
            status_code=400,
            detail="El repuesto indicado no pertenece al pedido de compra"
        )

    cantidad_pendiente = (
        item.cantidad_solicitada - item.cantidad_recibida
    )

    if cantidad_recibida < 1:
        raise HTTPException(
            status_code=400,
            detail="La cantidad recibida debe ser mayor a cero"
        )

    if cantidad_recibida > cantidad_pendiente:
        raise HTTPException(
            status_code=400,
            detail="La cantidad ingresada supera las unidades pendientes a recibir del pedido de compra"
        )

    # Buscar y bloquear el repuesto.
    repuesto = session.exec(
        select(Repuesto).where(
            Repuesto.codigo == codigo_repuesto
        ).with_for_update()
    ).first()

    if repuesto is None:
        raise HTTPException(
            status_code=404,
            detail="El repuesto no existe en el inventario"
        )

    try:
        # Buscar o crear la ubicación.
        ubicacion = session.get(
            Ubicacion,
            ubicacion_codigo
        )

        if ubicacion is None:
            ubicacion = Ubicacion(
                codigo=ubicacion_codigo,
                descripcion=ubicacion_descripcion
            )

            session.add(ubicacion)
            session.flush()

        # Actualizar las cantidades.
        item.cantidad_recibida += cantidad_recibida

        repuesto.stock_fisico += cantidad_recibida
        repuesto.ubicacion_codigo = ubicacion_codigo

        # Registrar la recepción.
        recepcion = Recepcion(
            pedido_id=pedido_id,
            codigo_repuesto=codigo_repuesto,
            ubicacion_codigo=ubicacion_codigo,
            cantidad_recibida=cantidad_recibida
        )

        session.add(recepcion)

        # Obtener el ID de la recepción.
        session.flush()

        # LD-05: registrar la entrada con su responsable
        # y una referencia individual de la recepción.
        movimiento = MovimientoStock(
            codigo_repuesto=codigo_repuesto,
            tipo="entrada",
            cantidad=cantidad_recibida,
            referencia=(
                f"pedido:{pedido_id};"
                f"recepcion:{recepcion.id}"
            ),
            usuario_id=usuario_id
        )

        session.add(movimiento)

        # Consultar todos los ítems del pedido.
        items_pedido = session.exec(
            select(PedidoItem).where(
                PedidoItem.pedido_id == pedido_id
            )
        ).all()

        # Verificar si el pedido está completo.
        pedido_completo = bool(items_pedido) and all(
            item_pedido.cantidad_recibida
            >= item_pedido.cantidad_solicitada
            for item_pedido in items_pedido
        )

        if pedido_completo:
            pedido.estado = "completado"
        else:
            pedido.estado = "pendiente"

        session.add(pedido)

        # Confirmar todos los cambios juntos.
        session.flush()
        session.commit()

    except SQLAlchemyError as error:
        session.rollback()

        print(f"ERROR DE POSTGRESQL: {error}")

        raise HTTPException(
            status_code=500,
            detail="Error. No se pudo registrar la recepción en la base de datos"
        )

    # Actualizar los datos del repuesto.
    session.refresh(repuesto)

    return {
        "pedidoId": pedido_id,
        "cantidadRecibida": cantidad_recibida,
        "repuesto": {
            "codigo": repuesto.codigo,
            "nombre": repuesto.nombre,
            "lote": repuesto.lote,
            "stockFisico": repuesto.stock_fisico,
            "stockReservado": repuesto.stock_reservado,
            "stockDisponible": repuesto.stock_disponible,
            "umbralMinimo": repuesto.umbral_minimo
        }
    }

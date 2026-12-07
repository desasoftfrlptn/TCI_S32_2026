from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models.mantenimiento import Maquina, MaquinaRepuesto
from app.models.stock import Repuesto
from app.repositories import maquinas as repo
from app.schemas.maquinas import AsociacionesActualizar, MaquinaCrear


class CatalogoNoEncontrado(Exception):
    pass


class ConflictoCatalogo(Exception):
    pass


def _agregar_repuestos(session: Session, maquina: str, datos: AsociacionesActualizar):
    existentes = set(datos.repuestos_existentes)
    nuevos = {repuesto.codigo for repuesto in datos.repuestos_nuevos}
    if len(nuevos) != len(datos.repuestos_nuevos) or existentes & nuevos:
        raise ConflictoCatalogo("Hay códigos de repuesto repetidos en la solicitud")

    encontrados = repo.codigos_repuestos_existentes(session, existentes | nuevos)
    if faltantes := existentes - encontrados:
        raise CatalogoNoEncontrado(f"No existen los repuestos: {', '.join(sorted(faltantes))}")
    if repetidos := nuevos & encontrados:
        raise ConflictoCatalogo(f"Ya existen los repuestos: {', '.join(sorted(repetidos))}")

    repuestos_nuevos = sorted(datos.repuestos_nuevos, key=lambda repuesto: repuesto.codigo)
    session.add_all(Repuesto(**repuesto.model_dump()) for repuesto in repuestos_nuevos)
    session.flush()

    vinculados = repo.codigos_repuestos_asociados(session, maquina)
    session.add_all(
        MaquinaRepuesto(codigo_maquina=maquina, codigo_repuesto=codigo)
        for codigo in sorted((existentes | nuevos) - vinculados)
    )


def _guardar(session: Session, maquina: Maquina, datos: AsociacionesActualizar):
    try:
        session.flush()
        _agregar_repuestos(session, maquina.codigo, datos)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if restriccion == "maquinas_pkey":
            raise ConflictoCatalogo("Ya existe una máquina con ese código") from error
        if restriccion == "repuestos_pkey":
            raise ConflictoCatalogo("Ya existe un repuesto con uno de los códigos nuevos") from error
        raise
    except Exception:
        session.rollback()
        raise


def registrar(session: Session, datos: MaquinaCrear) -> Maquina:
    maquina = Maquina(**datos.model_dump(exclude={"repuestos_existentes", "repuestos_nuevos"}))
    session.add(maquina)
    _guardar(session, maquina, datos)
    session.refresh(maquina)
    return maquina


def agregar_asociaciones(session: Session, codigo: str, datos: AsociacionesActualizar):
    maquina = repo.bloquear_maquina(session, codigo)
    if maquina is None:
        raise CatalogoNoEncontrado("La máquina indicada no existe")
    _guardar(session, maquina, datos)

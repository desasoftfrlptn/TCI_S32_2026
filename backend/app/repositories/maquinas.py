from sqlmodel import Session, select

from app.models.mantenimiento import Maquina, MaquinaRepuesto
from app.models.stock import Repuesto, Ubicacion


def bloquear_maquina(session: Session, codigo: str):
    return session.exec(select(Maquina).where(Maquina.codigo == codigo).with_for_update()).first()


def codigos_repuestos_existentes(session: Session, codigos: set[str]) -> set[str]:
    if not codigos:
        return set()
    return set(session.exec(select(Repuesto.codigo).where(Repuesto.codigo.in_(codigos))).all())


def codigos_repuestos_asociados(session: Session, maquina: str) -> set[str]:
    return set(session.exec(select(MaquinaRepuesto.codigo_repuesto).where(
        MaquinaRepuesto.codigo_maquina == maquina
    )).all())


def listar_repuestos_asociados(session: Session, maquina: str):
    return session.exec(
        select(Repuesto, Ubicacion)
        .join(MaquinaRepuesto, MaquinaRepuesto.codigo_repuesto == Repuesto.codigo)
        .outerjoin(Ubicacion, Ubicacion.codigo == Repuesto.ubicacion_codigo)
        .where(MaquinaRepuesto.codigo_maquina == maquina)
        .order_by(Repuesto.codigo)
    ).all()

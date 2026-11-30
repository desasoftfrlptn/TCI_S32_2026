"""Agregar mantenimiento preventivo y trazabilidad de reservas."""

import sqlalchemy as sa
from alembic import op

revision = "b64c6df8180a"
down_revision = "9e0413a3a1ef"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mantenimientos_preventivos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("codigo_maquina", sa.String(), sa.ForeignKey("maquinas.codigo"), nullable=False),
        sa.Column("descripcion", sa.String(), nullable=False),
        sa.Column("fecha_programada", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(), nullable=False),
        sa.CheckConstraint("estado IN ('planificado', 'en_curso', 'finalizado')", name="ck_preventivos_estado"),
    )
    op.add_column("reservas", sa.Column("mantenimiento_preventivo_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_reservas_mantenimiento_preventivo", "reservas", "mantenimientos_preventivos",
        ["mantenimiento_preventivo_id"], ["id"],
    )
    op.create_index("ix_reservas_mantenimiento_preventivo_id", "reservas", ["mantenimiento_preventivo_id"])
    op.create_unique_constraint("uq_reservas_origen", "reservas", ["id", "mantenimiento_preventivo_id", "codigo_repuesto"])

    op.add_column("usos_repuesto", sa.Column("mantenimiento_preventivo_id", sa.Integer(), nullable=True))
    op.add_column("usos_repuesto", sa.Column("reserva_id", sa.Integer(), nullable=True))
    op.alter_column("usos_repuesto", "reparacion_id", existing_type=sa.Integer(), nullable=True)
    op.create_unique_constraint("uq_usos_repuesto_reserva_id", "usos_repuesto", ["reserva_id"])
    op.create_foreign_key(
        "fk_usos_repuesto_mantenimiento_preventivo", "usos_repuesto", "mantenimientos_preventivos",
        ["mantenimiento_preventivo_id"], ["id"],
    )
    op.create_foreign_key(
        "fk_usos_repuesto_reserva_preventivo", "usos_repuesto", "reservas",
        ["reserva_id", "mantenimiento_preventivo_id", "codigo_repuesto"],
        ["id", "mantenimiento_preventivo_id", "codigo_repuesto"],
    )
    op.create_check_constraint(
        "ck_usos_repuesto_origen", "usos_repuesto",
        "(reparacion_id IS NOT NULL AND mantenimiento_preventivo_id IS NULL AND reserva_id IS NULL) OR "
        "(reparacion_id IS NULL AND mantenimiento_preventivo_id IS NOT NULL AND reserva_id IS NOT NULL)",
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(sa.text(
        "LOCK TABLE mantenimientos_preventivos, reservas, usos_repuesto IN ACCESS EXCLUSIVE MODE"
    ))
    if connection.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM mantenimientos_preventivos)")):
        raise RuntimeError("La reversión perdería datos de mantenimiento preventivo")

    op.drop_constraint("ck_usos_repuesto_origen", "usos_repuesto", type_="check")
    op.drop_constraint("fk_usos_repuesto_reserva_preventivo", "usos_repuesto", type_="foreignkey")
    op.drop_constraint("fk_usos_repuesto_mantenimiento_preventivo", "usos_repuesto", type_="foreignkey")
    op.drop_constraint("uq_usos_repuesto_reserva_id", "usos_repuesto", type_="unique")
    op.alter_column("usos_repuesto", "reparacion_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column("usos_repuesto", "reserva_id")
    op.drop_column("usos_repuesto", "mantenimiento_preventivo_id")
    op.drop_constraint("uq_reservas_origen", "reservas", type_="unique")
    op.drop_index("ix_reservas_mantenimiento_preventivo_id", table_name="reservas")
    op.drop_constraint("fk_reservas_mantenimiento_preventivo", "reservas", type_="foreignkey")
    op.drop_column("reservas", "mantenimiento_preventivo_id")
    op.drop_table("mantenimientos_preventivos")

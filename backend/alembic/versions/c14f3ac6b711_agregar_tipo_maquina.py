"""Registrar el tipo de máquina sin asignarlo a ejemplares históricos."""

import sqlalchemy as sa
from alembic import op

revision = "c14f3ac6b711"
down_revision = "aa129547a6f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("maquinas", sa.Column("tipo", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("maquinas", "tipo")

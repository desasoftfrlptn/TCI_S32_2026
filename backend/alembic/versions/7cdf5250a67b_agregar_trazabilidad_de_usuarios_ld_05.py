
"""agregar trazabilidad de usuarios LD-05

Revision ID: 7cdf5250a67b
Revises: 797daa31202e
Create Date: 2026-12-07 01:58:30.256814

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7cdf5250a67b'
down_revision: Union[str, Sequence[str], None] = '797daa31202e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.add_column(
        'movimientos_stock',
        sa.Column(
            'usuario_id',
            sa.Integer(),
            nullable=True
        )
    )

    op.create_foreign_key(
        'fk_movimientos_stock_usuario_id',
        'movimientos_stock',
        'usuarios',
        ['usuario_id'],
        ['id']
    )

    op.add_column(
        'usos_repuesto',
        sa.Column(
            'usuario_id',
            sa.Integer(),
            nullable=True
        )
    )

    op.create_foreign_key(
        'fk_usos_repuesto_usuario_id',
        'usos_repuesto',
        'usuarios',
        ['usuario_id'],
        ['id']
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_constraint(
        'fk_usos_repuesto_usuario_id',
        'usos_repuesto',
        type_='foreignkey'
    )

    op.drop_column(
        'usos_repuesto',
        'usuario_id'
    )

    op.drop_constraint(
        'fk_movimientos_stock_usuario_id',
        'movimientos_stock',
        type_='foreignkey'
    )

    op.drop_column(
        'movimientos_stock',
        'usuario_id'
    )

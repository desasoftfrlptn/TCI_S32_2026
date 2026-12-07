
"""agregar informes de resolucion LD-05

Revision ID: 797daa31202e
Revises: b64c6df8180a
Create Date: 2026-12-07 01:44:20.842601

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '797daa31202e'
down_revision: Union[str, Sequence[str], None] = 'b64c6df8180a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table(
        'informes_resolucion',

        sa.Column(
            'id',
            sa.Integer(),
            nullable=False
        ),

        sa.Column(
            'reparacion_id',
            sa.Integer(),
            nullable=False
        ),

        sa.Column(
            'usuario_id',
            sa.Integer(),
            nullable=False
        ),

        sa.Column(
            'descripcion',
            sqlmodel.sql.sqltypes.AutoString(),
            nullable=False
        ),

        sa.Column(
            'fecha_hora',
            sqlmodel.sql.sqltypes.UTCDateTime(),
            nullable=False
        ),

        sa.ForeignKeyConstraint(
            ['reparacion_id'],
            ['reparaciones.id']
        ),

        sa.ForeignKeyConstraint(
            ['usuario_id'],
            ['usuarios.id']
        ),

        sa.PrimaryKeyConstraint('id'),

        sa.UniqueConstraint('reparacion_id')
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_table('informes_resolucion')

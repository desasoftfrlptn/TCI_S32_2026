"""unificar migraciones LD05 y asociaciones de maquinas

Revision ID: 7066d47d729b
Revises: 7cdf5250a67b, aa129547a6f0
Create Date: 2026-12-07 12:16:26.980485

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7066d47d729b'
down_revision: Union[str, Sequence[str], None] = ('7cdf5250a67b', 'aa129547a6f0')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

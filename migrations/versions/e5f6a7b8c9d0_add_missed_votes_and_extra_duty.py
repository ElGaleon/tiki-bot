"""add missed votes and extra equipment duty

Revision ID: e5f6a7b8c9d0
Revises: 4bf72b8c7dad
Create Date: 2026-12-14 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, Sequence[str], None] = '4bf72b8c7dad'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Native ADD COLUMN, no batch: batch would recreate the tables and, with
    # foreign_keys=ON, cascade-delete every row that references them.
    op.add_column(
        "players",
        sa.Column("missed_votes", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "equipment_duties",
        sa.Column("extra", sa.Boolean(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("equipment_duties", "extra")
    op.drop_column("players", "missed_votes")

"""add training end time

Revision ID: 2848b98c14f3
Revises: 99496ec6e32a
Create Date: 2026-11-26 15:50:32.755479

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2848b98c14f3'
down_revision: Union[str, Sequence[str], None] = '99496ec6e32a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Native ADD/DROP COLUMN, no batch: batch recreates the table and, with
    # foreign_keys=ON, dropping training_sessions cascades into attendance and carpool.
    op.add_column("recurring_trainings", sa.Column("end_time", sa.Time(), nullable=True))
    op.add_column("training_sessions", sa.Column("end_time", sa.Time(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("training_sessions", "end_time")
    op.drop_column("recurring_trainings", "end_time")

"""add carpool requests and shower flag

Revision ID: b7c1d2e3f4a5
Revises: 90370d2165df
Create Date: 2026-12-03 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7c1d2e3f4a5'
down_revision: Union[str, Sequence[str], None] = '90370d2165df'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Native ADD/DROP COLUMN, no batch: batch recreates the table and, with
    # foreign_keys=ON, dropping carpool_offers cascades into carpool_rides.
    op.add_column(
        "carpool_offers",
        sa.Column("shower_after", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.create_table(
        "carpool_requests",
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("place", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["training_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("session_id", "player_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("carpool_requests")
    op.drop_column("carpool_offers", "shower_after")

"""Add communication temporal feature columns.

Revision ID: 8c4e6a1b2d90
Revises: 7da7f0d84f7b
"""

from alembic import op
import sqlalchemy as sa


revision = "8c4e6a1b2d90"
down_revision = "7da7f0d84f7b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "communication_features",
        sa.Column("message_interval_s", sa.Float(), nullable=True),
    )
    op.add_column(
        "communication_features",
        sa.Column("message_interval_deviation_s", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column(
        "communication_features",
        "message_interval_deviation_s",
    )
    op.drop_column(
        "communication_features",
        "message_interval_s",
    )
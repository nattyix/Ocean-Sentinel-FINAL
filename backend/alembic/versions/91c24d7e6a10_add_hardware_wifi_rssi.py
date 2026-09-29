"""add nullable hardware Wi-Fi RSSI

Revision ID: 91c24d7e6a10
Revises: 7f3c9a2b4d01
Create Date: 2026-09-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "91c24d7e6a10"
down_revision: str | None = "7f3c9a2b4d01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "hardware_telemetry",
        sa.Column("wifi_rssi_dbm", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("hardware_telemetry", "wifi_rssi_dbm")

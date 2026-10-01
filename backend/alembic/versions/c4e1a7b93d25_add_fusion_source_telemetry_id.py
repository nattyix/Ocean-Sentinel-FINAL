"""add fusion_results.source_telemetry_id

Revision ID: c4e1a7b93d25
Revises: 91c24d7e6a10
Create Date: 2026-09-29

Null for every historical and manually-triggered row, so existing records are
untouched. The unique constraint is what stops the telemetry-triggered worker
writing a second record for a packet it has already inferred.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4e1a7b93d25"
down_revision: str | None = "91c24d7e6a10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "fusion_results",
        sa.Column("source_telemetry_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_fusion_results_source_telemetry_id",
        "fusion_results",
        ["source_telemetry_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_fusion_results_source_telemetry_id", table_name="fusion_results")
    op.drop_column("fusion_results", "source_telemetry_id")

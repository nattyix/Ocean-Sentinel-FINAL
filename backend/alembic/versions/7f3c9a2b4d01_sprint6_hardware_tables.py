"""sprint6: hardware telemetry + command tables

Revision ID: 7f3c9a2b4d01
Revises: 0215463e907a
Create Date: 2026-08-11

Physical vessel prototype (Sprint 6): the ESP32 posts real sensor telemetry
into ``hardware_telemetry`` (deduplicated on device_id+sequence) and polls
risk-driven alert commands from ``hardware_commands``, acknowledging them on
application.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7f3c9a2b4d01"
down_revision: Union[str, None] = "0215463e907a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hardware_telemetry",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(length=64), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("timestamp_ms", sa.Integer(), nullable=False),
        sa.Column("firmware_version", sa.String(length=32), nullable=False),
        sa.Column("uptime_s", sa.Integer(), nullable=False),
        sa.Column("accelerometer", sa.JSON(), nullable=False),
        sa.Column("gyroscope", sa.JSON(), nullable=False),
        sa.Column("magnetic_field", sa.JSON(), nullable=False),
        sa.Column("sensor_status", sa.JSON(), nullable=False),
        sa.Column("device_status", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_hardware_telemetry_device_id"), "hardware_telemetry", ["device_id"], unique=False
    )
    op.create_index(
        op.f("ix_hardware_telemetry_received_at"),
        "hardware_telemetry",
        ["received_at"],
        unique=False,
    )

    op.create_table(
        "hardware_commands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(length=64), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("command", sa.String(length=16), nullable=False),
        sa.Column("risk_tier", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("message", sa.String(length=256), nullable=False),
        sa.Column("nav_advisory", sa.JSON(), nullable=True),
        sa.Column("acked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_hardware_commands_device_id"), "hardware_commands", ["device_id"], unique=False
    )
    op.create_index(
        op.f("ix_hardware_commands_issued_at"), "hardware_commands", ["issued_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_hardware_commands_issued_at"), table_name="hardware_commands")
    op.drop_index(op.f("ix_hardware_commands_device_id"), table_name="hardware_commands")
    op.drop_table("hardware_commands")

    op.drop_index(op.f("ix_hardware_telemetry_received_at"), table_name="hardware_telemetry")
    op.drop_index(op.f("ix_hardware_telemetry_device_id"), table_name="hardware_telemetry")
    op.drop_table("hardware_telemetry")

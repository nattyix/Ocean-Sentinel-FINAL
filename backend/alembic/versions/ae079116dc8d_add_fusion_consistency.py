"""add fusion consistency

Revision ID: ae079116dc8d
Revises: 32c9b79f2645
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "ae079116dc8d"
down_revision: Union[str, None] = "32c9b79f2645"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing fusion_results rows predate the consistency field.
    # Add the column temporarily as nullable so those rows can be
    # populated before enforcing NOT NULL.
    op.add_column(
        "fusion_results",
        sa.Column("consistency", sa.JSON(), nullable=True),
    )

    # Existing historical Fusion results have no stored consistency
    # calculation. Preserve those records with an explicit diagnostic
    # indicating that consistency was not available at prediction time.
    op.execute(
        sa.text(
            """
            UPDATE fusion_results
            SET consistency = :fallback
            WHERE consistency IS NULL
            """
        ).bindparams(
            sa.bindparam(
                "fallback",
                '{"consistency_score": 0.0,'
                '"consistency_level": "INSUFFICIENT_DATA",'
                '"available_modules": [],'
                '"risk_scores": {},'
                '"highest_risk_module": null,'
                '"lowest_risk_module": null,'
                '"risk_score_range": 0.0,'
                '"standard_deviation": 0.0,'
                '"disagreement_modules": []}',
                type_=sa.JSON(),
            )
        )
    )

    # All existing rows now contain a valid JSON value.
    op.alter_column(
        "fusion_results",
        "consistency",
        existing_type=sa.JSON(),
        nullable=False,
    )


def downgrade() -> None:
    op.drop_column("fusion_results", "consistency")
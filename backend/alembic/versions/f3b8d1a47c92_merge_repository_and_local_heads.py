"""merge repository and local migration heads

Revision ID: f3b8d1a47c92
Revises: ae079116dc8d, c4e1a7b93d25
Create Date: 2026-09-30

Both branches forked from 7f3c9a2b4d01 (sprint 6 hardware tables):

  repository: 7da7f0d84f7b -> 8c4e6a1b2d90 -> 32c9b79f2645 -> ae079116dc8d
  local:      91c24d7e6a10 -> c4e1a7b93d25

This revision only joins the two histories. Alembic already applies each branch
in order, so by the time this runs both sets of columns, indexes and tables
exist. There is nothing left to create, which is why upgrade() and downgrade()
are both intentionally empty -- a merge point must not re-apply either side's
DDL, or the second branch would fail on already-existing objects.

Existing databases stamp this revision without changing their schema. A fresh
database walks 7f3c9a2b4d01 down both branches and then reaches this merge.
"""

from collections.abc import Sequence

revision: str = "f3b8d1a47c92"
down_revision: tuple[str, str] = ("ae079116dc8d", "c4e1a7b93d25")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Both branches are already applied; nothing to do at the merge point."""


def downgrade() -> None:
    """Both branches stay applied; nothing to undo at the merge point."""

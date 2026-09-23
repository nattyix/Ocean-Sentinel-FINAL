"""SQLAlchemy declarative base.

All ORM models (added in Sprint 2+ alongside the AI pipeline) inherit
from this Base so Alembic autogenerate can discover them via a single
import point (app.db.base -> app.models.*).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""

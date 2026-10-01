"""Shared pytest fixtures.

API/pipeline integration tests run against an in-memory SQLite database
(created fresh per test) rather than requiring a live Postgres instance —
keeps CI fast and dependency-free. The ORM models use only
cross-dialect-portable column types, so this is a faithful stand-in;
Postgres-specific behavior (if any is ever added) would need a separate
Postgres-backed test tier.
"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - registers all tables on Base.metadata
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.hardware.comm_test import comm_test


@pytest.fixture(autouse=True)
def reset_comm_test() -> Generator[None, None, None]:
    """Keep process-local communication-test state from leaking between tests."""
    comm_test.reset()
    try:
        yield
    finally:
        comm_test.reset()


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()

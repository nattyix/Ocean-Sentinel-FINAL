"""Health check endpoint.

Deliberately does not touch the database or Redis — it reports that
the API process itself is up. Dependency health (DB/cache reachability)
belongs in a separate readiness probe once those integrations carry
real traffic, so this endpoint stays a fast, reliable liveness check.
"""

from fastapi import APIRouter

from app.schemas.health import SystemStatus

router = APIRouter(tags=["health"])


@router.get("/health", response_model=SystemStatus, summary="Liveness check")
def get_health() -> SystemStatus:
    return SystemStatus()

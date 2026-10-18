"""Shared FastAPI dependencies for query-parameter parsing.

`Annotated[PageParams, Query()]` (FastAPI's "Query model" feature) turns
out to be unreliable in FastAPI 0.115.6 when combined with additional
plain query parameters on the same route — the whole model then gets
treated as a single required field instead of being flattened (reproduced
and confirmed during Sprint 2 development). Declaring the individual
query parameters explicitly here and assembling `PageParams` in one place
avoids that bug and keeps every endpoint's signature consistent.
"""

import secrets
from datetime import datetime
from typing import Annotated

from fastapi import Header, HTTPException, Query, status

from app.core.config import get_settings
from app.schemas.common import PageParams


def require_device_token(x_device_token: Annotated[str | None, Header()] = None) -> None:
    """Guard the device-facing endpoints with a shared secret.

    The ESP32 authenticates with an `X-Device-Token` header carrying the
    DEVICE_TOKEN it was flashed with. When `settings.device_token` is unset
    (the development default, and what the test suite relies on) the check is
    skipped entirely, so local demos keep working unchanged. Production
    deployments must set DEVICE_TOKEN, at which point a missing or wrong token
    is rejected with 401 and never reaches the database.
    """

    expected = get_settings().device_token
    if not expected:
        return
    if not x_device_token or not secrets.compare_digest(x_device_token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid device token",
        )


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500, alias="pageSize")] = 50,
    start: Annotated[datetime | None, Query()] = None,
    end: Annotated[datetime | None, Query()] = None,
) -> PageParams:
    return PageParams(page=page, page_size=page_size, start=start, end=end)

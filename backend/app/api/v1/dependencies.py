"""Shared FastAPI dependencies for query-parameter parsing.

`Annotated[PageParams, Query()]` (FastAPI's "Query model" feature) turns
out to be unreliable in FastAPI 0.115.6 when combined with additional
plain query parameters on the same route — the whole model then gets
treated as a single required field instead of being flattened (reproduced
and confirmed during Sprint 2 development). Declaring the individual
query parameters explicitly here and assembling `PageParams` in one place
avoids that bug and keeps every endpoint's signature consistent.
"""

from datetime import datetime
from typing import Annotated

from fastapi import Query

from app.schemas.common import PageParams


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500, alias="pageSize")] = 50,
    start: Annotated[datetime | None, Query()] = None,
    end: Annotated[datetime | None, Query()] = None,
) -> PageParams:
    return PageParams(page=page, page_size=page_size, start=start, end=end)

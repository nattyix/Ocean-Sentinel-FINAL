"""Shared schema primitives: pagination and date-range filtering."""

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams(BaseModel):
    """Query parameters accepted by every paginated list endpoint."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=500, serialization_alias="pageSize")
    start: datetime | None = Field(default=None, description="Inclusive range start (ISO 8601)")
    end: datetime | None = Field(default=None, description="Inclusive range end (ISO 8601)")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    """Generic paginated response envelope."""

    items: list[T]
    page: int
    page_size: int = Field(serialization_alias="pageSize")
    total: int

    model_config = {"populate_by_name": True}

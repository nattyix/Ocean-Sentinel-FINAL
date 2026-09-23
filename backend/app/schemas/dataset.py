"""Schemas for dataset-level status and data-quality reporting."""

from datetime import datetime

from pydantic import BaseModel, Field


class DatasetSummary(BaseModel):
    """Row count + freshness for one pillar's dataset."""

    pillar: str
    row_count: int = Field(serialization_alias="rowCount")
    fixture_row_count: int = Field(serialization_alias="fixtureRowCount")
    earliest_timestamp: datetime | None = Field(
        default=None, serialization_alias="earliestTimestamp"
    )
    latest_timestamp: datetime | None = Field(default=None, serialization_alias="latestTimestamp")
    station_count: int = Field(serialization_alias="stationCount")

    model_config = {"populate_by_name": True}


class DatasetsStatus(BaseModel):
    """Response shape for GET /api/v1/datasets/status."""

    wave: DatasetSummary
    geomagnetic: DatasetSummary
    communication: DatasetSummary
    images: DatasetSummary
    generated_at: datetime = Field(serialization_alias="generatedAt")

    model_config = {"populate_by_name": True}


class QualityCheckResult(BaseModel):
    """A single named validation check and its outcome."""

    check_name: str = Field(serialization_alias="checkName")
    passed: bool
    detail: str

    model_config = {"populate_by_name": True}


class DataQualityReport(BaseModel):
    """Response shape for GET /api/v1/health/data."""

    pillar: str
    checks: list[QualityCheckResult]
    all_passed: bool = Field(serialization_alias="allPassed")
    generated_at: datetime = Field(serialization_alias="generatedAt")

    model_config = {"populate_by_name": True}

"""Pydantic schemas for the ocean/sea-state image dataset."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.image import DatasetSplit, SeaStateLabel


class OceanImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int | None
    file_path: str
    captured_at: datetime
    split: DatasetSplit
    label: SeaStateLabel
    source: str
    is_augmented: bool
    width_px: int | None
    height_px: int | None
    latitude: float | None
    longitude: float | None

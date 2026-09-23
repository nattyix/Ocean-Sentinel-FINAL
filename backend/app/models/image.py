"""Ocean imagery dataset tables.

Metadata only — actual image files live on disk (or object storage in
production) under datasets/processed/images/{split}/{class}/, this
table just indexes them for the API and the CV training pipeline
(Sprint 3+) to query without scanning the filesystem.
"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.sensor import SensorMetadata


class DatasetSplit(StrEnum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


class SeaStateLabel(StrEnum):
    CALM = "calm"
    MODERATE = "moderate"
    ROUGH = "rough"
    SEVERE = "severe"
    EXTREME = "extreme"


class OceanImage(Base):
    __tablename__ = "ocean_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int | None] = mapped_column(ForeignKey("sensor_metadata.id"), nullable=True)
    file_path: Mapped[str] = mapped_column(String(512))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    split: Mapped[DatasetSplit] = mapped_column(Enum(DatasetSplit))
    label: Mapped[SeaStateLabel] = mapped_column(Enum(SeaStateLabel))
    source: Mapped[str] = mapped_column(String(64))  # e.g. "satellite", "augmented"
    is_augmented: Mapped[bool] = mapped_column(default=False)

    width_px: Mapped[int | None] = mapped_column(nullable=True)
    height_px: Mapped[int | None] = mapped_column(nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)

    station: Mapped["SensorMetadata"] = relationship(back_populates="ocean_images")

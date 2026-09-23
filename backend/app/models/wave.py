"""Wave measurement + engineered wave feature tables.

Raw ingested readings and derived features are stored in separate
tables (per the SDD's principle of keeping raw data immutable) so
feature engineering can be recomputed/versioned without mutating the
original NDBC readings.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.sensor import SensorMetadata


class WaveMeasurement(Base):
    """Raw buoy reading as ingested from NOAA NDBC (or a fixture in dev)."""

    __tablename__ = "wave_measurements"
    __table_args__ = (Index("ix_wave_station_timestamp", "station_id", "timestamp"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    wave_height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    dominant_wave_period_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    water_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    air_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    atmospheric_pressure_hpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)

    source: Mapped[str] = mapped_column(String(32), default="NOAA-NDBC")
    is_fixture: Mapped[bool] = mapped_column(default=False)

    station: Mapped["SensorMetadata"] = relationship(back_populates="wave_measurements")


class WaveFeature(Base):
    """Engineered features derived from a window of WaveMeasurement rows."""

    __tablename__ = "wave_features"
    __table_args__ = (Index("ix_wave_feature_station_timestamp", "station_id", "timestamp"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    wave_height_rolling_mean_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    wave_height_rolling_std_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    wave_energy: Mapped[float | None] = mapped_column(Float, nullable=True)
    pressure_trend_hpa_per_hr: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_trend_mps_per_hr: Mapped[float | None] = mapped_column(Float, nullable=True)

    feature_version: Mapped[str] = mapped_column(String(16), default="v1")

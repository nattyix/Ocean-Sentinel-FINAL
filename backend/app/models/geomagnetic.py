"""Geomagnetic measurement + engineered feature tables.

Values are normalized at ingestion (see
app.services.preprocessing.normalization) so magnetic_intensity_nt and
magnetic_anomaly_nt are always in nanotesla regardless of the source
grid's native units.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.sensor import SensorMetadata


class GeomagneticMeasurement(Base):
    __tablename__ = "geomagnetic_measurements"
    __table_args__ = (Index("ix_geomag_station_timestamp", "station_id", "timestamp"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    magnetic_intensity_nt: Mapped[float] = mapped_column(Float)
    magnetic_x_nt: Mapped[float] = mapped_column(Float)
    magnetic_y_nt: Mapped[float] = mapped_column(Float)
    magnetic_z_nt: Mapped[float] = mapped_column(Float)
    magnetic_anomaly_nt: Mapped[float] = mapped_column(Float)
    kp_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    dst_index: Mapped[float | None] = mapped_column(Float, nullable=True)

    source: Mapped[str] = mapped_column(String(32), default="EMAG2")
    is_fixture: Mapped[bool] = mapped_column(default=False)

    station: Mapped["SensorMetadata"] = relationship(back_populates="geomagnetic_measurements")


class GeomagneticFeature(Base):
    __tablename__ = "geomagnetic_features"
    __table_args__ = (Index("ix_geomag_feature_station_timestamp", "station_id", "timestamp"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("sensor_metadata.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    magnetic_deviation_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    kp_rate_of_change: Mapped[float | None] = mapped_column(Float, nullable=True)
    intensity_rolling_mean_nt: Mapped[float | None] = mapped_column(Float, nullable=True)

    feature_version: Mapped[str] = mapped_column(String(16), default="v1")

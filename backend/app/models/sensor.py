"""Sensor/station metadata — shared by all four pillars.

A "sensor" here is deliberately generic (buoy, geomagnetic observatory,
comm relay, or imagery source) so downstream tables can reference one
station table instead of duplicating lat/lon/name columns four times.
"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.anomaly import AnomalyEvent
    from app.models.communication import CommunicationEvent
    from app.models.geomagnetic import GeomagneticMeasurement
    from app.models.image import OceanImage
    from app.models.wave import WaveMeasurement


class SensorType(StrEnum):
    BUOY = "buoy"
    GEOMAGNETIC = "geomagnetic"
    COMM_RELAY = "comm_relay"
    IMAGERY = "imagery"


class SensorMetadata(Base):
    __tablename__ = "sensor_metadata"

    id: Mapped[int] = mapped_column(primary_key=True)
    station_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    sensor_type: Mapped[SensorType] = mapped_column(Enum(SensorType))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(64))  # e.g. "NOAA-NDBC", "NOAA-SWPC", "simulated"
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    wave_measurements: Mapped[list["WaveMeasurement"]] = relationship(back_populates="station")
    geomagnetic_measurements: Mapped[list["GeomagneticMeasurement"]] = relationship(
        back_populates="station"
    )
    communication_events: Mapped[list["CommunicationEvent"]] = relationship(
        back_populates="station"
    )
    ocean_images: Mapped[list["OceanImage"]] = relationship(back_populates="station")
    anomaly_events: Mapped[list["AnomalyEvent"]] = relationship(back_populates="station")

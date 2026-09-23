"""Pydantic schemas for geomagnetic measurements and features."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GeomagneticMeasurementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    timestamp: datetime
    latitude: float
    longitude: float
    magnetic_intensity_nt: float
    magnetic_x_nt: float
    magnetic_y_nt: float
    magnetic_z_nt: float
    magnetic_anomaly_nt: float
    kp_index: float | None
    dst_index: float | None
    source: str
    is_fixture: bool


class GeomagneticFeatureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    timestamp: datetime
    magnetic_deviation_score: float | None
    kp_rate_of_change: float | None
    intensity_rolling_mean_nt: float | None
    feature_version: str

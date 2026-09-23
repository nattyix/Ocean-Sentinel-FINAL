"""Pydantic schemas for wave measurements and features."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class WaveMeasurementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    timestamp: datetime
    wave_height_m: float | None
    dominant_wave_period_s: float | None
    wind_speed_mps: float | None
    wind_direction_deg: float | None
    water_temp_c: float | None
    air_temp_c: float | None
    atmospheric_pressure_hpa: float | None
    current_speed_mps: float | None
    source: str
    is_fixture: bool


class WaveFeatureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    timestamp: datetime
    wave_height_rolling_mean_m: float | None
    wave_height_rolling_std_m: float | None
    wave_energy: float | None
    pressure_trend_hpa_per_hr: float | None
    wind_trend_mps_per_hr: float | None
    feature_version: str

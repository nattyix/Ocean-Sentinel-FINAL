"""Pydantic schemas for simulated maritime communication events."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CommunicationEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    timestamp: datetime
    latency_ms: float
    packet_loss_pct: float
    signal_strength_dbm: float
    satellite_link_up: bool
    dropout_duration_s: float
    is_simulated: bool
    injected_anomaly_type: str | None


class CommunicationFeatureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    timestamp: datetime
    reliability_score: float
    rolling_dropout_rate: float | None
    feature_version: str

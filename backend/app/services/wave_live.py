"""Helpers for building live Wave AI inference inputs from stored NOAA-NDBC data."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.sensor import SensorMetadata
from app.models.wave import WaveFeature, WaveMeasurement


WAVE_STATION_CODE = "46042"
WAVE_STATION_NAME = "Monterey Bay"
WAVE_SOURCE = "NOAA-NDBC"

# Observations older than this are still usable for inference but are marked stale.
WAVE_LIVE_FRESHNESS_SECONDS = 6 * 60 * 60


def build_latest_wave_payload(
    db: Session,
) -> tuple[dict[str, float], dict[str, Any]] | None:
    """Build a complete Wave model payload from the newest real NOAA record.

    Returns:
        A tuple containing the nine-feature model payload and live-data metadata,
        or None when no complete observation is available.
    """
    station = db.execute(
        select(SensorMetadata).where(
            SensorMetadata.station_code == WAVE_STATION_CODE
        )
    ).scalar_one_or_none()

    if station is None:
        return None

    measurements = list(
        db.execute(
            select(WaveMeasurement)
            .where(
                WaveMeasurement.station_id == station.id,
                WaveMeasurement.source == WAVE_SOURCE,
                WaveMeasurement.is_fixture.is_(False),
            )
            .order_by(
                WaveMeasurement.timestamp.desc(),
                WaveMeasurement.id.desc(),
            )
            .limit(100)
        ).scalars()
    )

    for measurement in measurements:
        raw_values = [
            measurement.wave_height_m,
            measurement.dominant_wave_period_s,
            measurement.wind_speed_mps,
            measurement.atmospheric_pressure_hpa,
        ]

        if any(value is None for value in raw_values):
            continue

        feature = db.execute(
            select(WaveFeature)
            .where(
                WaveFeature.station_id == station.id,
                WaveFeature.timestamp == measurement.timestamp,
            )
            .order_by(WaveFeature.id.desc())
            .limit(1)
        ).scalar_one_or_none()

        if feature is None:
            continue

        feature_values = [
            feature.wave_height_rolling_mean_m,
            feature.wave_height_rolling_std_m,
            feature.wave_energy,
            feature.pressure_trend_hpa_per_hr,
            feature.wind_trend_mps_per_hr,
        ]

        if any(value is None for value in feature_values):
            continue

        timestamp = measurement.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=UTC)

        age_seconds = max(
            0.0,
            (datetime.now(UTC) - timestamp).total_seconds(),
        )

        is_fresh = age_seconds <= WAVE_LIVE_FRESHNESS_SECONDS

        payload = {
            "wave_height_m": float(measurement.wave_height_m),
            "dominant_wave_period_s": float(
                measurement.dominant_wave_period_s
            ),
            "wind_speed_mps": float(measurement.wind_speed_mps),
            "atmospheric_pressure_hpa": float(
                measurement.atmospheric_pressure_hpa
            ),
            "wave_height_rolling_mean_m": float(
                feature.wave_height_rolling_mean_m
            ),
            "wave_height_rolling_std_m": float(
                feature.wave_height_rolling_std_m
            ),
            "wave_energy": float(feature.wave_energy),
            "pressure_trend_hpa_per_hr": float(
                feature.pressure_trend_hpa_per_hr
            ),
            "wind_trend_mps_per_hr": float(
                feature.wind_trend_mps_per_hr
            ),
        }

        metadata = {
            "station_code": WAVE_STATION_CODE,
            "station_name": WAVE_STATION_NAME,
            "source": WAVE_SOURCE,
            "observation_timestamp": timestamp.isoformat(),
            "data_age_seconds": age_seconds,
            "data_status": "fresh" if is_fresh else "stale",
            "freshness_threshold_seconds": WAVE_LIVE_FRESHNESS_SECONDS,
        }

        return payload, metadata

    return None

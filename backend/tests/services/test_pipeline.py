"""Integration tests for the full ingest -> clean -> feature -> store pipeline."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.wave import WaveFeature, WaveMeasurement
from app.services.pipeline import run_communication_pipeline, run_wave_pipeline


def _sample_wave_records() -> list[dict]:
    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    return [
        {
            "station_id": None,
            "timestamp": base,
            "wave_height_m": 2.0,
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 8.0,
            "wind_direction_deg": 270.0,
            "water_temp_c": 15.5,
            "air_temp_c": 16.0,
            "atmospheric_pressure_hpa": 1015.0,
            "current_speed_mps": None,
            "source": "NOAA-NDBC-fixture",
            "is_fixture": True,
        },
        {
            "station_id": None,
            "timestamp": base,  # intentional duplicate timestamp for the same implicit station
            "wave_height_m": 2.0,
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 8.0,
            "wind_direction_deg": 270.0,
            "water_temp_c": 15.5,
            "air_temp_c": 16.0,
            "atmospheric_pressure_hpa": 1015.0,
            "current_speed_mps": None,
            "source": "NOAA-NDBC-fixture",
            "is_fixture": True,
        },
    ]


def test_run_wave_pipeline_stores_raw_and_feature_rows(db_session: Session) -> None:
    records = _sample_wave_records()
    # dedup key is (station_id, timestamp) and both records share station_id=None
    # pre-assignment, so this also exercises the dedup step end-to-end.
    for r in records:
        r["station_id"] = 1  # pretend pre-resolved for dedup key purposes in this unit test

    run = run_wave_pipeline(
        db_session,
        station_code="TEST-001",
        station_name="Test Buoy",
        latitude=36.8,
        longitude=-122.0,
        raw_records=records,
    )

    assert run.had_errors is False
    stored = db_session.execute(select(WaveMeasurement)).scalars().all()
    assert len(stored) == 1  # the duplicate was correctly dropped

    features = db_session.execute(select(WaveFeature)).scalars().all()
    assert len(features) == 1


def test_run_wave_pipeline_nulls_implausible_values(db_session: Session) -> None:
    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    records = [
        {
            "station_id": None,
            "timestamp": base,
            "wave_height_m": 500.0,  # implausible — should be nulled, not dropped
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 8.0,
            "wind_direction_deg": 270.0,
            "water_temp_c": 15.5,
            "air_temp_c": 16.0,
            "atmospheric_pressure_hpa": 1015.0,
            "current_speed_mps": None,
            "source": "NOAA-NDBC-fixture",
            "is_fixture": True,
        }
    ]

    run_wave_pipeline(
        db_session,
        station_code="TEST-002",
        station_name="Test Buoy 2",
        latitude=36.8,
        longitude=-122.0,
        raw_records=records,
    )

    stored = db_session.execute(select(WaveMeasurement)).scalars().all()
    assert len(stored) == 1
    assert stored[0].wave_height_m is None


def test_run_communication_pipeline_stores_events(db_session: Session) -> None:
    from app.models.communication import CommunicationEvent

    base = datetime(2026, 7, 15, 0, 0, tzinfo=UTC)
    records = [
        {
            "station_id": None,
            "timestamp": base,
            "latency_ms": 450.0,
            "packet_loss_pct": 0.5,
            "signal_strength_dbm": -85.0,
            "satellite_link_up": True,
            "dropout_duration_s": 0.0,
            "is_simulated": True,
            "injected_anomaly_type": None,
        }
    ]

    run = run_communication_pipeline(
        db_session,
        station_code="COMM-TEST-001",
        station_name="Test Relay",
        latitude=36.8,
        longitude=-122.0,
        raw_records=records,
    )

    assert run.had_errors is False
    stored = db_session.execute(select(CommunicationEvent)).scalars().all()
    assert len(stored) == 1
    assert stored[0].is_simulated is True

"""Tests for app.services.ingestion.comm_simulator."""

from datetime import UTC, datetime

from app.services.ingestion.comm_simulator import (
    CommSimulatorConfig,
    event_to_record,
    generate_comm_series,
)


def test_generate_comm_series_is_reproducible_with_same_seed() -> None:
    start = datetime(2026, 7, 15, tzinfo=UTC)
    series_a = generate_comm_series(start, count=20, seed=7)
    series_b = generate_comm_series(start, count=20, seed=7)
    assert [e.latency_ms for e in series_a] == [e.latency_ms for e in series_b]


def test_generate_comm_series_different_seeds_differ() -> None:
    start = datetime(2026, 7, 15, tzinfo=UTC)
    series_a = generate_comm_series(start, count=20, seed=1)
    series_b = generate_comm_series(start, count=20, seed=2)
    assert [e.latency_ms for e in series_a] != [e.latency_ms for e in series_b]


def test_generate_comm_series_produces_requested_count() -> None:
    start = datetime(2026, 7, 15, tzinfo=UTC)
    series = generate_comm_series(start, count=15, seed=1)
    assert len(series) == 15


def test_dropout_anomaly_forces_link_down() -> None:
    start = datetime(2026, 7, 15, tzinfo=UTC)
    config = CommSimulatorConfig(anomaly_probability=1.0)
    # With probability 1.0, every event is anomalous; assert at least one
    # dropout-type event forces satellite_link_up False across a large batch.
    series = generate_comm_series(start, count=200, config=config, seed=3)
    dropout_events = [e for e in series if e.injected_anomaly_type == "dropout"]
    assert len(dropout_events) > 0
    assert all(not e.satellite_link_up for e in dropout_events)


def test_event_to_record_marks_simulated() -> None:
    start = datetime(2026, 7, 15, tzinfo=UTC)
    event = generate_comm_series(start, count=1, seed=1)[0]
    record = event_to_record(station_db_id=5, event=event)
    assert record["is_simulated"] is True
    assert record["station_id"] == 5

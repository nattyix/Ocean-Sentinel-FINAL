"""Tests for app.services.features.communication_features."""

from app.services.features.communication_features import (
    compute_communication_features,
    compute_reliability_score,
)


def test_reliability_score_perfect_conditions() -> None:
    score = compute_reliability_score(packet_loss_pct=0.0, latency_ms=0.0, satellite_link_up=True)
    assert score == 1.0


def test_reliability_score_link_down_caps_score_low() -> None:
    score = compute_reliability_score(packet_loss_pct=0.0, latency_ms=0.0, satellite_link_up=False)
    assert score < 0.5


def test_reliability_score_high_packet_loss_reduces_score() -> None:
    good = compute_reliability_score(packet_loss_pct=1.0, latency_ms=100.0, satellite_link_up=True)
    bad = compute_reliability_score(packet_loss_pct=90.0, latency_ms=100.0, satellite_link_up=True)
    assert bad < good


def test_compute_communication_features_shape() -> None:
    features = compute_communication_features(
        packet_loss_pct=[0.5, 1.0, 80.0],
        latency_ms=[400.0, 420.0, 3000.0],
        satellite_link_up=[True, True, False],
        rolling_window=2,
    )
    assert len(features) == 3
    assert features[2]["reliability_score"] < features[0]["reliability_score"]

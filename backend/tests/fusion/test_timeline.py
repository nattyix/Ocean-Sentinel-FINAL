"""Tests for the risk timeline projection heuristic."""

from app.services.fusion.timeline import compute_trend, project_timeline


def test_project_timeline_returns_five_horizons() -> None:
    points = project_timeline(current_risk_score=0.8, current_confidence=0.9)
    assert [p.horizon for p in points] == ["current", "30min", "1h", "6h", "24h"]


def test_project_timeline_confidence_decreases_with_horizon() -> None:
    points = project_timeline(current_risk_score=0.5, current_confidence=0.9)
    confidences = [p.confidence for p in points]
    assert confidences == sorted(confidences, reverse=True)


def test_project_timeline_high_risk_regresses_toward_baseline() -> None:
    points = project_timeline(current_risk_score=0.95, current_confidence=0.9)
    assert points[-1].risk_score < points[0].risk_score  # 24h pulled down from a high start


def test_project_timeline_low_risk_regresses_upward_toward_baseline() -> None:
    points = project_timeline(current_risk_score=0.05, current_confidence=0.9)
    assert points[-1].risk_score > points[0].risk_score  # 24h pulled up from a low start


def test_compute_trend_worsening() -> None:
    points = project_timeline(current_risk_score=0.05, current_confidence=0.9)
    assert compute_trend(points) == "worsening"


def test_compute_trend_improving() -> None:
    points = project_timeline(current_risk_score=0.95, current_confidence=0.9)
    assert compute_trend(points) == "improving"

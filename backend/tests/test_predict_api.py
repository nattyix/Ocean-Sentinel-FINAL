"""Tests for the /api/v1/predict/* and /api/v1/model-insights endpoints."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.inference import model_loader
from ml.shared import registry

FIXTURE_WAVE_DIR = Path(__file__).resolve().parent / "fixtures" / "wave_synthetic"


@pytest.fixture(autouse=True)
def _isolated_artifacts_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "ARTIFACTS_ROOT", tmp_path)
    model_loader.clear_model_cache()
    yield
    model_loader.clear_model_cache()


def test_predict_wave_returns_503_when_untrained(client: TestClient) -> None:
    response = client.post(
        "/api/v1/predict/wave",
        json={
            "wave_height_m": 2.0,
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 8.0,
            "atmospheric_pressure_hpa": 1013.0,
            "wave_height_rolling_mean_m": 2.0,
            "wave_height_rolling_std_m": 0.2,
            "wave_energy": 2.2,
            "pressure_trend_hpa_per_hr": 0.0,
            "wind_trend_mps_per_hr": 0.0,
        },
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_predict_wave_returns_full_contract_when_trained(client: TestClient) -> None:
    from ml.wave.train import train

    train(raw_dir=FIXTURE_WAVE_DIR)

    response = client.post(
        "/api/v1/predict/wave",
        json={
            "wave_height_m": 5.5,
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 16.0,
            "atmospheric_pressure_hpa": 990.0,
            "wave_height_rolling_mean_m": 2.0,
            "wave_height_rolling_std_m": 0.3,
            "wave_energy": 16.0,
            "pressure_trend_hpa_per_hr": -3.0,
            "wind_trend_mps_per_hr": 4.0,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert "isAnomaly" in body
    assert "confidence" in body
    assert "processingTimeMs" in body
    assert "modelVersion" in body
    assert "topContributingFeatures" in body
    assert len(body["topContributingFeatures"]) == 5


def test_predict_wave_rejects_malformed_input(client: TestClient) -> None:
    response = client.post("/api/v1/predict/wave", json={"wave_height_m": "not-a-number"})
    assert response.status_code == 422


def test_predict_network_returns_503_when_untrained(client: TestClient) -> None:
    response = client.post(
        "/api/v1/predict/network",
        json={
            "latency_ms": 400.0,
            "packet_loss_pct": 1.0,
            "signal_strength_dbm": -80.0,
            "dropout_duration_s": 0.0,
            "reliability_score": 0.9,
            "rolling_dropout_rate": 0.0,
        },
    )
    assert response.status_code == 503


def test_model_insights_reports_untrained_engines(client: TestClient) -> None:
    response = client.get("/api/v1/model-insights")
    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"wave", "geomagnetic", "communication", "cv"}
    for engine_data in body.values():
        assert engine_data["trained"] is False


def test_model_insights_unknown_engine_404(client: TestClient) -> None:
    response = client.get("/api/v1/model-insights/not_a_real_engine")
    assert response.status_code == 404

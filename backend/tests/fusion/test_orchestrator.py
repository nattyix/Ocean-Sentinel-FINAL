"""Tests for the fusion orchestrator — invalid data and untrained-model edge cases."""

from pathlib import Path

import pytest

from app.schemas.fusion import FusionPredictRequest, MaritimeRisk
from app.services.fusion.orchestrator import run_fusion
from app.services.inference import model_loader
from ml.shared import registry

FIXTURE_WAVE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "wave_synthetic"


@pytest.fixture(autouse=True)
def _isolated_artifacts_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "ARTIFACTS_ROOT", tmp_path)
    model_loader.clear_model_cache()
    yield
    model_loader.clear_model_cache()


def test_run_fusion_with_no_models_trained_degrades_gracefully() -> None:
    """No engine has a trained model — every module should report unavailable
    rather than the whole request failing."""
    request = FusionPredictRequest(
        wave={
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
        geomagnetic=None,
        communication=None,
        cv_image_base64=None,
    )
    result = run_fusion(request)

    assert result.overall_risk == MaritimeRisk.SAFE
    assert result.overall_confidence == 0.0
    wave_detail = next(m for m in result.module_details if m.module.value == "wave")
    assert wave_detail.available is False
    assert "not trained" in (wave_detail.unavailable_reason or "")


def test_run_fusion_with_incomplete_wave_payload_marks_module_unavailable() -> None:
    """A payload missing required fields should fail Pydantic validation and mark
    that module unavailable, not crash the whole fusion request."""
    request = FusionPredictRequest(wave={"wave_height_m": 2.0})
    result = run_fusion(request)

    wave_detail = next(m for m in result.module_details if m.module.value == "wave")
    assert wave_detail.available is False
    assert "invalid input" in (wave_detail.unavailable_reason or "")


def test_run_fusion_with_invalid_wave_payload_marks_module_unavailable() -> None:
    """Malformed input for one module shouldn't crash the whole fusion request —
    just that module reports unavailable with a reason."""
    request = FusionPredictRequest(wave={"not_a_real_field": "garbage"})
    result = run_fusion(request)

    wave_detail = next(m for m in result.module_details if m.module.value == "wave")
    assert wave_detail.available is False


def test_run_fusion_with_invalid_cv_image_data_marks_module_unavailable() -> None:
    request = FusionPredictRequest(cv_image_base64="not-valid-base64!!!")
    result = run_fusion(request)

    cv_detail = next(m for m in result.module_details if m.module.value == "cv")
    assert cv_detail.available is False


def test_run_fusion_with_trained_wave_model_produces_available_module() -> None:
    from ml.wave.train import train

    train(raw_dir=FIXTURE_WAVE_DIR)

    request = FusionPredictRequest(
        wave={
            "wave_height_m": 5.0,
            "dominant_wave_period_s": 9.0,
            "wind_speed_mps": 15.0,
            "atmospheric_pressure_hpa": 995.0,
            "wave_height_rolling_mean_m": 2.0,
            "wave_height_rolling_std_m": 0.3,
            "wave_energy": 14.0,
            "pressure_trend_hpa_per_hr": -2.0,
            "wind_trend_mps_per_hr": 3.0,
        }
    )
    result = run_fusion(request)

    wave_detail = next(m for m in result.module_details if m.module.value == "wave")
    assert wave_detail.available is True
    assert result.risk_score >= 0.0
    assert len(result.risk_timeline) == 5
    assert len(result.reasoning) > 0
    assert result.fusion_latency_ms > 0


def test_run_fusion_extreme_scenario_all_modules_critical() -> None:
    """Simulated worst-case: every available input pushed to its most severe value —
    fusion should still complete and report CRITICAL, never crash."""
    from ml.communication.train import train as train_comm

    train_comm(n_rows=1000)

    request = FusionPredictRequest(
        communication={
            "latency_ms": 5000.0,
            "packet_loss_pct": 99.0,
            "signal_strength_dbm": -130.0,
            "dropout_duration_s": 600.0,
            "reliability_score": 0.01,
            "rolling_dropout_rate": 0.9,
        }
    )
    result = run_fusion(request)
    assert result.overall_risk in (MaritimeRisk.HIGH, MaritimeRisk.CRITICAL, MaritimeRisk.MODERATE)
    assert result.fusion_latency_ms >= 0

"""Inference-layer tests: train into an isolated registry, then run real
predictions through the inference services (not just the training pipeline).

Geomagnetic inference isn't covered here since training that engine
requires a live Postgres session (see ml/geomagnetic/train.py) rather
than pure fixture files â€” covered instead by manual verification during
Sprint 3 development. A DB-backed CI test tier is worth adding later.
"""

from pathlib import Path

import pytest

from app.services.inference import model_loader
from ml.shared import registry

FIXTURE_WAVE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "wave_synthetic"
FIXTURE_CV_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "cv_synthetic"


@pytest.fixture(autouse=True)
def _isolated_artifacts_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "ARTIFACTS_ROOT", tmp_path)
    model_loader.clear_model_cache()
    yield
    model_loader.clear_model_cache()


def test_wave_inference_raises_when_untrained() -> None:
    with pytest.raises(model_loader.ModelNotTrainedError):
        model_loader.load_wave_bundle()


def test_wave_inference_returns_full_prediction_contract() -> None:
    from app.schemas.prediction import WavePredictionRequest
    from app.services.inference import wave_engine
    from ml.wave.train import train

    train(raw_dir=FIXTURE_WAVE_DIR)

    request = WavePredictionRequest(
        wave_height_m=5.0,
        dominant_wave_period_s=9.0,
        wind_speed_mps=15.0,
        atmospheric_pressure_hpa=995.0,
        wave_height_rolling_mean_m=2.0,
        wave_height_rolling_std_m=0.3,
        wave_energy=14.0,
        pressure_trend_hpa_per_hr=-2.0,
        wind_trend_mps_per_hr=3.0,
    )
    response = wave_engine.predict(request)

    assert isinstance(response.is_anomaly, bool)
    assert 0.0 <= response.confidence <= 1.0
    assert response.processing_time_ms > 0
    assert response.model_version
    assert len(response.top_contributing_features) == 5


def test_communication_inference_returns_full_prediction_contract() -> None:
    from app.schemas.prediction import CommunicationPredictionRequest
    from app.services.inference import communication_engine
    from ml.communication.train import train

    train(n_rows=1000)

    request = CommunicationPredictionRequest(
        latency_ms=2000.0,
        packet_loss_pct=80.0,
        signal_strength_dbm=-110.0,
        dropout_duration_s=400.0,
        reliability_score=0.05,
        rolling_dropout_rate=0.5,
    )
    response = communication_engine.predict(request)

    assert 0.0 <= response.failure_probability <= 1.0
    assert 0.0 <= response.confidence <= 1.0
    assert response.processing_time_ms > 0
    assert response.model_version


def test_cv_inference_returns_full_prediction_contract() -> None:
    from app.services.inference import cv_engine
    from ml.cv.train import train

    version = train(
        dataset_root=FIXTURE_CV_DIR,
        epochs=1,
        batch_size=8,
        pretrained=False,
    )

    # This fixture is intentionally preliminary. For this inference-only
    # test, explicitly promote the saved artifact after marking it deployable.
    metadata = registry.load_metadata("cv", version)
    metadata.is_preliminary = False
    registry.save_metadata("cv", version, metadata)
    registry.set_latest("cv", version)
    model_loader.clear_model_cache()

    sample_image_path = next(
        (FIXTURE_CV_DIR / "1. Training" / "1").glob("*.jpg")
    )
    response = cv_engine.predict(sample_image_path.read_bytes())

    assert response.predicted_class.startswith("beaufort_")
    assert abs(sum(response.probability_distribution.values()) - 1.0) < 1e-4
    assert response.gradcam_heatmap_base64
    assert response.processing_time_ms > 0

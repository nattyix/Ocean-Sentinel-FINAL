"""End-to-end training pipeline smoke tests.

Each test trains a real (tiny) model into an isolated tmp registry —
never the real models/artifacts/ — and asserts the pipeline completes
and produces the expected saved artifacts. These are slower than the
pure-function tests above by design (they exercise the full
ingest -> train -> evaluate -> save chain), but still fast (seconds,
not minutes) since they run on small fixture/generated data.
"""

from pathlib import Path

import pytest

from ml.shared import registry

FIXTURE_WAVE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "wave_synthetic"
FIXTURE_CV_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "cv_synthetic"


@pytest.fixture(autouse=True)
def _isolated_artifacts_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "ARTIFACTS_ROOT", tmp_path)


def test_wave_training_pipeline_saves_valid_registry_entry() -> None:
    from ml.wave.train import train

    version = train(raw_dir=FIXTURE_WAVE_DIR)

    assert registry.get_latest_version("wave") == version
    metadata = registry.load_metadata("wave", version)
    assert metadata.engine == "wave"
    assert metadata.model_class in {"isolation_forest", "lstm_autoencoder"}

    report = registry.load_training_report("wave", version)
    assert "model_comparison" in report
    assert set(report["model_comparison"].keys()) == {"isolation_forest", "lstm_autoencoder"}

    d = registry.version_dir("wave", version)
    assert (d / "isolation_forest.pkl").exists()
    assert (d / "lstm_autoencoder.pt").exists()
    assert (d / "scaler.pkl").exists()


def test_communication_training_pipeline_saves_valid_registry_entry() -> None:
    from ml.communication.train import train

    version = train(n_rows=1000)

    metadata = registry.load_metadata("communication", version)
    assert metadata.model_class in {"isolation_forest", "random_forest"}
    assert metadata.is_preliminary is False  # simulator generates unlimited real-label data

    report = registry.load_training_report("communication", version)
    assert report["ground_truth_method"] == "exact simulator injection log"


def test_cv_training_pipeline_saves_valid_registry_entry() -> None:
    from ml.cv.train import train

    version = train(dataset_root=FIXTURE_CV_DIR, epochs=1, batch_size=8, pretrained=False)

    metadata = registry.load_metadata("cv", version)
    assert metadata.model_class == "mobilenet_v2"
    assert metadata.is_preliminary is True  # tiny synthetic fixture

    report = registry.load_training_report("cv", version)
    assert "confusion_matrix" in report
    assert "class_names" in report
    assert len(report["class_names"]) == 4

    d = registry.version_dir("cv", version)
    assert (d / "mobilenet_v2.pt").exists()
    assert (d / "gradcam_samples").is_dir()
    assert len(list((d / "gradcam_samples").glob("*.png"))) > 0

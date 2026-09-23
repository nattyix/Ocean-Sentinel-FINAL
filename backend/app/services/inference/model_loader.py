"""Loads the 'latest' version of each engine's model(s) once at process
startup and caches them in memory — inference endpoints must never hit
disk on every request.

Each engine's loaded bundle is intentionally a plain dataclass rather
than a generic dict, so callers get type-checked access to exactly the
artifacts that engine needs (e.g. the wave engine has two candidate
models + a scaler; the CV engine has one torch model + class names).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import joblib
import torch

from ml.cv.model import build_model as build_cv_model
from ml.shared.registry import ModelMetadata, get_latest_version, load_metadata, version_dir
from ml.wave.dataset import FEATURE_COLUMNS as WAVE_FEATURES
from ml.wave.model import LSTMAutoencoder


class ModelNotTrainedError(Exception):
    """Raised when an engine's model registry has no trained version yet."""


@dataclass
class WaveModelBundle:
    metadata: ModelMetadata
    isolation_forest: Any
    lstm_autoencoder: LSTMAutoencoder | None
    scaler: Any


@dataclass
class GeomagneticModelBundle:
    metadata: ModelMetadata
    isolation_forest: Any
    one_class_svm: Any
    scaler: Any


@dataclass
class CommunicationModelBundle:
    metadata: ModelMetadata
    isolation_forest: Any
    random_forest: Any
    scaler: Any


@dataclass
class CVModelBundle:
    metadata: ModelMetadata
    model: torch.nn.Module
    class_names: list[str]


def _require_latest_version(engine: str) -> str:
    version = get_latest_version(engine)
    if version is None:
        raise ModelNotTrainedError(
            f"No trained model found for engine '{engine}'. Run "
            f"`python -m ml.{engine}.train` first."
        )
    return version


@lru_cache(maxsize=1)
def load_wave_bundle() -> WaveModelBundle:
    version = _require_latest_version("wave")
    d = version_dir("wave", version)
    metadata = load_metadata("wave", version)

    lstm_model = None
    lstm_path = d / "lstm_autoencoder.pt"
    if lstm_path.exists():
        lstm_model = LSTMAutoencoder(n_features=len(WAVE_FEATURES))
        lstm_model.load_state_dict(torch.load(lstm_path, map_location="cpu"))
        lstm_model.eval()

    return WaveModelBundle(
        metadata=metadata,
        isolation_forest=joblib.load(d / "isolation_forest.pkl"),
        lstm_autoencoder=lstm_model,
        scaler=joblib.load(d / "scaler.pkl"),
    )


@lru_cache(maxsize=1)
def load_geomagnetic_bundle() -> GeomagneticModelBundle:
    version = _require_latest_version("geomagnetic")
    d = version_dir("geomagnetic", version)
    return GeomagneticModelBundle(
        metadata=load_metadata("geomagnetic", version),
        isolation_forest=joblib.load(d / "isolation_forest.pkl"),
        one_class_svm=joblib.load(d / "one_class_svm.pkl"),
        scaler=joblib.load(d / "scaler.pkl"),
    )


@lru_cache(maxsize=1)
def load_communication_bundle() -> CommunicationModelBundle:
    version = _require_latest_version("communication")
    d = version_dir("communication", version)
    return CommunicationModelBundle(
        metadata=load_metadata("communication", version),
        isolation_forest=joblib.load(d / "isolation_forest.pkl"),
        random_forest=joblib.load(d / "random_forest.pkl"),
        scaler=joblib.load(d / "scaler.pkl"),
    )


@lru_cache(maxsize=1)
def load_cv_bundle() -> CVModelBundle:
    version = _require_latest_version("cv")
    d = version_dir("cv", version)
    metadata = load_metadata("cv", version)
    class_names = metadata.extra.get("class_names", [])

    model = build_cv_model(n_classes=len(class_names), freeze_backbone=True, pretrained=False)
    model.load_state_dict(torch.load(d / "mobilenet_v2.pt", map_location="cpu"))
    model.eval()

    return CVModelBundle(metadata=metadata, model=model, class_names=class_names)


def clear_model_cache() -> None:
    """Used by tests to force a reload after training a new version."""
    load_wave_bundle.cache_clear()
    load_geomagnetic_bundle.cache_clear()
    load_communication_bundle.cache_clear()
    load_cv_bundle.cache_clear()

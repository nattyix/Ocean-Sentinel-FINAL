"""Model insights endpoint — backs the AI Performance Dashboard.

Reads training reports + metadata straight from the model registry
(ml/shared/registry.py) rather than duplicating that data into the
database — the registry's on-disk JSON is already the source of truth.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.core.exceptions import NotFoundError
from ml.shared.registry import get_latest_version, load_metadata, load_training_report

router = APIRouter(prefix="/model-insights", tags=["model-insights"])

_ENGINES = ["wave", "geomagnetic", "communication", "cv"]


@router.get("", summary="Training report + metadata for every trained engine")
def get_model_insights() -> dict[str, dict[str, Any]]:
    insights: dict[str, dict[str, Any]] = {}
    for engine in _ENGINES:
        version = get_latest_version(engine)
        if version is None:
            insights[engine] = {"trained": False}
            continue

        metadata = load_metadata(engine, version)
        report = load_training_report(engine, version)
        insights[engine] = {
            "trained": True,
            "version": version,
            "trained_at": metadata.trained_at,
            "model_class": metadata.model_class,
            "is_preliminary": metadata.is_preliminary,
            "preliminary_note": metadata.preliminary_note,
            "report": report,
        }
    return insights


@router.get("/{engine}", summary="Training report + metadata for one engine")
def get_engine_insights(engine: str) -> dict[str, Any]:
    if engine not in _ENGINES:
        raise NotFoundError(f"Unknown engine '{engine}'. Valid engines: {_ENGINES}")

    version = get_latest_version(engine)
    if version is None:
        raise NotFoundError(f"Engine '{engine}' has no trained model yet.")

    metadata = load_metadata(engine, version)
    report = load_training_report(engine, version)
    return {
        "trained": True,
        "version": version,
        "trained_at": metadata.trained_at,
        "model_class": metadata.model_class,
        "is_preliminary": metadata.is_preliminary,
        "preliminary_note": metadata.preliminary_note,
        "report": report,
    }

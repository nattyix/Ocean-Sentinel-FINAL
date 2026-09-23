"""Model registry: versioning, metadata storage, and controlled deployment.

Every trained model (regardless of engine or framework) is saved through
this module so all four AI engines share one consistent on-disk layout
and metadata schema, rather than each engine inventing its own save/load
convention.

Layout on disk:
    models/artifacts/{engine}/{version}/
        model.{pt,pkl}          -- the serialized model
        scaler.pkl              -- fitted feature scaler, if applicable
        metadata.json            -- model metadata
        training_report.json    -- metrics, hyperparameters, comparisons
    models/artifacts/{engine}/latest.json
        -- explicit deployment pointer: {"version": "..."}

Versions are timestamp-based (UTC, sortable).

Deployment governance:
    A version becomes the deployed version only through an explicit
    set_latest() call. Before the pointer is changed, the requested
    version is validated to ensure that it is a complete model artifact.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal


ARTIFACTS_ROOT = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "models"
    / "artifacts"
)

ModelFramework = Literal["sklearn", "torch"]


@dataclass
class ModelMetadata:
    """Everything needed to describe, reload, and explain a trained model."""

    engine: str
    version: str
    framework: ModelFramework
    model_class: str
    trained_at: str
    feature_names: list[str]
    hyperparameters: dict[str, Any]
    random_seed: int
    dataset_summary: dict[str, Any]
    is_preliminary: bool = False
    preliminary_note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def new_version() -> str:
    """Generate a sortable UTC version string."""

    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


def engine_dir(engine: str) -> Path:
    """Return the artifact directory for an engine."""

    return ARTIFACTS_ROOT / engine


def version_dir(engine: str, version: str) -> Path:
    """Return the artifact directory for a specific model version."""

    return engine_dir(engine) / version


def save_metadata(engine: str, version: str, metadata: ModelMetadata) -> None:
    """Save model metadata inside the versioned artifact directory."""

    target_dir = version_dir(engine, version)
    target_dir.mkdir(parents=True, exist_ok=True)

    with (target_dir / "metadata.json").open("w", encoding="utf-8") as f:
        json.dump(asdict(metadata), f, indent=2, default=str)


def save_training_report(
    engine: str,
    version: str,
    report: dict[str, Any],
) -> None:
    """Save the training/evaluation report for a model version."""

    target_dir = version_dir(engine, version)
    target_dir.mkdir(parents=True, exist_ok=True)

    with (target_dir / "training_report.json").open(
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(report, f, indent=2, default=str)


def _validate_deployable_version(engine: str, version: str) -> Path:
    """Validate that a model version is complete before deployment.

    A deployment candidate must:
    - exist as a directory,
    - contain metadata.json,
    - contain training_report.json,
    - contain at least one serialized model artifact (.pkl or .pt),
    - have metadata matching the requested engine/version,
    - not be marked preliminary.
    """

    target_dir = version_dir(engine, version)

    if not target_dir.is_dir():
        raise ValueError(
            f"Cannot deploy {engine}/{version}: "
            "version directory does not exist."
        )

    metadata_path = target_dir / "metadata.json"
    report_path = target_dir / "training_report.json"

    if not metadata_path.is_file():
        raise ValueError(
            f"Cannot deploy {engine}/{version}: metadata.json is missing."
        )

    if not report_path.is_file():
        raise ValueError(
            f"Cannot deploy {engine}/{version}: "
            "training_report.json is missing."
        )

    model_files = list(target_dir.glob("*.pkl")) + list(
        target_dir.glob("*.pt")
    )

    if not model_files:
        raise ValueError(
            f"Cannot deploy {engine}/{version}: "
            "no serialized model artifact (.pkl or .pt) was found."
        )

    try:
        with metadata_path.open("r", encoding="utf-8") as f:
            metadata = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        raise ValueError(
            f"Cannot deploy {engine}/{version}: metadata.json is invalid."
        ) from exc

    if metadata.get("engine") != engine:
        raise ValueError(
            f"Cannot deploy {engine}/{version}: "
            f"metadata engine is {metadata.get('engine')!r}."
        )

    if metadata.get("version") != version:
        raise ValueError(
            f"Cannot deploy {engine}/{version}: "
            f"metadata version is {metadata.get('version')!r}."
        )

    if metadata.get("is_preliminary", False):
        raise ValueError(
            f"Cannot deploy {engine}/{version}: "
            "model is marked as preliminary."
        )

    return target_dir


def set_latest(engine: str, version: str) -> None:
    """Explicitly promote a validated model version to deployment.

    The deployment pointer is changed only after the complete artifact
    has passed validation. A bad or incomplete training run therefore
    cannot silently become the version served by the API.
    """

    _validate_deployable_version(engine, version)

    target_engine_dir = engine_dir(engine)
    target_engine_dir.mkdir(parents=True, exist_ok=True)

    latest_path = target_engine_dir / "latest.json"

    with latest_path.open("w", encoding="utf-8") as f:
        json.dump({"version": version}, f, indent=2)


def get_latest_version(engine: str) -> str | None:
    """Return the explicitly registered deployment version."""

    latest_file = engine_dir(engine) / "latest.json"

    if not latest_file.exists():
        return None

    try:
        with latest_file.open("r", encoding="utf-8") as f:
            payload: dict[str, str] = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        raise ValueError(
            f"Invalid deployment pointer for engine {engine!r}."
        ) from exc

    version = payload.get("version")

    if not version:
        raise ValueError(
            f"Deployment pointer for engine {engine!r} "
            "does not contain a version."
        )

    return version


def load_metadata(engine: str, version: str) -> ModelMetadata:
    """Load metadata for a specific model version."""

    with (version_dir(engine, version) / "metadata.json").open(
        encoding="utf-8"
    ) as f:
        data = json.load(f)

    return ModelMetadata(**data)


def load_training_report(
    engine: str,
    version: str,
) -> dict[str, Any]:
    """Load the training/evaluation report for a model version."""

    with (version_dir(engine, version) / "training_report.json").open(
        encoding="utf-8"
    ) as f:
        report: dict[str, Any] = json.load(f)

    return report


def list_versions(engine: str) -> list[str]:
    """List complete model-version directories in sorted order.

    Supporting directories such as CV calibration/error-analysis folders
    are excluded because they do not contain the required model metadata
    and training report.
    """

    d = engine_dir(engine)

    if not d.exists():
        return []

    versions: list[str] = []

    for candidate in d.iterdir():
        if not candidate.is_dir():
            continue

        if not (candidate / "metadata.json").is_file():
            continue

        if not (candidate / "training_report.json").is_file():
            continue

        versions.append(candidate.name)

    return sorted(versions)
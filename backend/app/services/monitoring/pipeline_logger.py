"""Structured logging + timing for data pipeline runs.

Every ingestion/preprocessing/feature run reports through `PipelineRun`
so import statistics, timing, and errors are captured uniformly instead
of each pillar's ingestion script logging ad hoc.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.logging import get_logger

logger = get_logger("app.pipeline")


@dataclass
class StepResult:
    step_name: str
    duration_ms: float
    records_in: int
    records_out: int
    error: str | None = None


@dataclass
class PipelineRun:
    """Accumulates per-step results for one ingestion pipeline execution."""

    pillar: str
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    steps: list[StepResult] = field(default_factory=list)

    @contextmanager
    def step(self, step_name: str, records_in: int = 0) -> Iterator[dict[str, int]]:
        """Context manager that times a step and records its outcome, even on failure."""
        started = time.perf_counter()
        error: str | None = None
        records_out = 0
        result_holder: dict[str, int] = {"records_out": 0}

        try:
            yield result_holder
            records_out = result_holder["records_out"]
        except Exception as exc:  # noqa: BLE001 - deliberately broad: we log then re-raise
            error = str(exc)
            logger.error("Pipeline step '%s' failed: %s", step_name, exc)
            raise
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            self.steps.append(
                StepResult(
                    step_name=step_name,
                    duration_ms=round(duration_ms, 2),
                    records_in=records_in,
                    records_out=records_out,
                    error=error,
                )
            )
            logger.info(
                "Pipeline step '%s' (%s): %d -> %d records in %.1fms%s",
                step_name,
                self.pillar,
                records_in,
                records_out,
                duration_ms,
                f" [ERROR: {error}]" if error else "",
            )

    @property
    def total_duration_ms(self) -> float:
        return sum(s.duration_ms for s in self.steps)

    @property
    def had_errors(self) -> bool:
        return any(s.error is not None for s in self.steps)

    def summary(self) -> dict[str, Any]:
        return {
            "pillar": self.pillar,
            "started_at": self.started_at.isoformat(),
            "total_duration_ms": round(self.total_duration_ms, 2),
            "had_errors": self.had_errors,
            "steps": [
                {
                    "step_name": s.step_name,
                    "duration_ms": s.duration_ms,
                    "records_in": s.records_in,
                    "records_out": s.records_out,
                    "error": s.error,
                }
                for s in self.steps
            ],
        }

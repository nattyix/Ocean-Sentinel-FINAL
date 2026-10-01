"""Telemetry-triggered fusion worker.

Closes the loop between the physical vessel and the AI pipeline:

    ESP32 -> persisted telemetry -> (this worker) -> run_fusion -> fusion_results

``POST /fusion/predict`` is pull-based: nothing called it automatically, so
telemetry accumulated while no risk assessment was running. This worker polls
the persisted telemetry table and runs the *existing* ``run_fusion`` service on
features derived from real packets, then persists through the existing
``history.log_fusion_result`` layer. It adds no second AI system, no separate
model, and no alternative persistence path.

Deliberate non-goals:

* It does **not** dispatch hardware commands. ``POST /fusion/predict`` couples
  inference to ``create_command`` (which drives the ESP32's LED/buzzer);
  automatically actuating hardware on a timer is not something to switch on
  implicitly. Only the observe -> infer -> persist half of the chain is
  automated here.
* It never fabricates input. If no engine's feature vector can be satisfied
  from real measurements, no record is written and the reason is logged.
* It never fabricates output either — a run that satisfies no engine would be a
  meaningless 0.0-risk row, so it is skipped rather than persisted.

**Current expected state: idle.** As of this writing no trained engine's feature
vector is satisfiable from the ESP32's real telemetry (see
``telemetry_features`` for the per-engine evidence), so the worker polls,
reports the gap once, and writes nothing. That is the correct outcome, not a
misconfiguration: the pipeline is live and will persist results automatically
the moment an in-domain source appears, with no change here.

Reliability properties:

* **Idempotent** — every run is keyed to the telemetry row that triggered it
  via a unique column, so a restart, a second worker process, or a re-poll
  cannot write a duplicate.
* **Throttled** — ``auto_inference_min_interval_s`` bounds how often fusion
  runs, independently of the device's 2 s transmit cadence. Intermediate
  packets are coalesced by design rather than inferred one-by-one.
* **Restart-safe** — progress is derived from the database, not from process
  memory, so a restart resumes without replaying or skipping.
* **Disconnect-safe** — a device that has gone quiet is not inferred on; stale
  packets are left alone until new ones actually arrive.
"""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.models.fusion import FusionResultRecord
from app.models.hardware import HardwareTelemetryRecord
from app.schemas.fusion import FusionPredictRequest
from app.services.fusion import history
from app.services.fusion.orchestrator import run_fusion
from app.services.fusion.telemetry_features import build_features

logger = get_logger(__name__)


def _as_utc_aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class TelemetryInferenceWorker:
    """Polls persisted telemetry and runs fusion on newly arrived packets."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Last state reported to the log, so a steady "nothing to infer from"
        # is logged once rather than on every poll.
        self._last_logged_state: str | None = None

    # --- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        if not self._settings.auto_inference_enabled:
            logger.info("Telemetry inference worker disabled by configuration")
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="telemetry-inference-worker", daemon=True
        )
        self._thread.start()
        logger.info(
            "Telemetry inference worker started (device=%s poll=%.1fs min_interval=%ds)",
            self._settings.default_hardware_device_id,
            self._settings.auto_inference_poll_interval_s,
            self._settings.auto_inference_min_interval_s,
        )

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5.0)
        self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - a worker must never die on one bad cycle
                logger.exception("Telemetry inference cycle failed; continuing")
            self._stop.wait(self._settings.auto_inference_poll_interval_s)

    # --- one cycle ---------------------------------------------------------

    def tick(self) -> FusionResultRecord | None:
        """Run at most one inference cycle. Returns the record it wrote, if any.

        Exposed separately from the thread loop so tests can drive it directly
        instead of sleeping.
        """
        device_id = self._settings.default_hardware_device_id

        db = self._session_factory()
        try:
            latest = self._newest_packet(db, device_id)
            if latest is None:
                return None

            # A quiet device means no new physical data; inferring from the
            # last known packet would just re-assert a stale reading.
            age_s = (
                datetime.now(UTC) - _as_utc_aware(latest.received_at)
            ).total_seconds()
            if age_s > self._settings.auto_inference_stale_after_s:
                return None

            if history.get_by_source_telemetry(db, latest.id) is not None:
                return None

            if not self._interval_elapsed(db):
                return None

            features = build_features(db, device_id)
            if not features.available_modules:
                # Logged only when the set of unavailable modules changes, so a
                # device that stays online-but-uninferrable does not fill the
                # log every poll.
                state = ",".join(sorted(features.reasons))
                if state != self._last_logged_state:
                    self._last_logged_state = state
                    logger.warning(
                        "Telemetry-triggered inference idle for device=%s: no trained engine's "
                        "feature vector can be satisfied from this device's real telemetry. "
                        "No record written (inventing values is not an option). Reasons -> %s",
                        device_id,
                        json.dumps(features.reasons, indent=2),
                    )
                return None

            for name, reason in features.reasons.items():
                logger.info("Module %s unavailable for device=%s: %s", name, device_id, reason)

            result = run_fusion(
                FusionPredictRequest(
                    wave=features.wave,
                    geomagnetic=features.geomagnetic,
                    communication=features.communication,
                    cv_image_base64=None,
                )
            )
            # No hardware_service.create_command here on purpose: this worker
            # observes and infers, it does not actuate.
            record = history.log_fusion_result(db, result, source_telemetry_id=latest.id)
            logger.info(
                "Telemetry-triggered inference device=%s telemetry_id=%s seq=%s risk=%s "
                "score=%.4f conf=%.4f modules=%s",
                device_id,
                latest.id,
                latest.sequence,
                result.overall_risk.value,
                result.risk_score,
                result.overall_confidence,
                ",".join(features.available_modules) or "none",
            )
            return record
        except IntegrityError:
            # Another worker/process won the race for this packet. The unique
            # constraint did its job; treat as already handled.
            db.rollback()
            logger.info("Inference for this telemetry packet already recorded; skipping")
            return None
        finally:
            db.close()

    # --- helpers -----------------------------------------------------------

    def _newest_packet(
        self, db: Session, device_id: str
    ) -> HardwareTelemetryRecord | None:
        return db.execute(
            select(HardwareTelemetryRecord)
            .where(HardwareTelemetryRecord.device_id == device_id)
            .order_by(
                HardwareTelemetryRecord.received_at.desc(),
                HardwareTelemetryRecord.id.desc(),
            )
            .limit(1)
        ).scalar_one_or_none()

    def _interval_elapsed(self, db: Session) -> bool:
        """Throttle: refuse to run again until the minimum interval has passed."""
        latest_record = db.execute(
            select(FusionResultRecord)
            .where(FusionResultRecord.source_telemetry_id.is_not(None))
            .order_by(FusionResultRecord.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest_record is None:
            return True
        elapsed = (
            datetime.now(UTC) - _as_utc_aware(latest_record.prediction_timestamp)
        ).total_seconds()
        return elapsed >= self._settings.auto_inference_min_interval_s


_worker: TelemetryInferenceWorker | None = None


def get_worker() -> TelemetryInferenceWorker:
    """Process-wide worker singleton."""
    global _worker
    if _worker is None:
        from app.db.session import SessionLocal

        _worker = TelemetryInferenceWorker(SessionLocal, get_settings())
    return _worker

"""Fusion Intelligence Engine endpoints."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.schemas.fusion import FusionPredictRequest, FusionResult
from app.schemas.hardware import CommandRequest
from app.services.fusion import history
from app.services.fusion.orchestrator import run_fusion
from app.services.fusion.telemetry_features import build_features, load_recent_telemetry
from app.services.hardware import service as hardware_service

router = APIRouter(prefix="/fusion", tags=["fusion"])


@router.post("/predict", response_model=FusionResult, summary="Run the Fusion Intelligence Engine")
def predict_fusion(request: FusionPredictRequest, db: Session = Depends(get_db)) -> FusionResult:
    result = run_fusion(request)
    history.log_fusion_result(db, result)
    # Sprint 6: the real Fusion Engine output drives the physical prototype.
    # The tier -> command mapping lives in app/services/hardware/alerting.py;
    # the ESP32 polls GET /hardware/command and applies it (LED + buzzer).
    hardware_service.create_command(
        db,
        CommandRequest(
            device_id=get_settings().default_hardware_device_id,
            risk_tier=result.overall_risk,
            source="fusion",
        ),
    )
    return result


@router.get("/latest", response_model=FusionResult, summary="Most recent fusion result")
def get_latest_fusion(db: Session = Depends(get_db)) -> FusionResult:
    record = history.get_latest(db)
    if record is None:
        raise NotFoundError("No fusion predictions have been run yet.")
    return _record_to_result(record)


@router.get("/history", response_model=list[FusionResult], summary="Recent fusion result history")
def get_fusion_history(limit: int = 50, db: Session = Depends(get_db)) -> list[FusionResult]:
    records = history.get_history(db, limit=limit)
    return [_record_to_result(r) for r in records]


@router.get("/telemetry-features", summary="Features the telemetry worker would currently derive")
def get_telemetry_features(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Read-only diagnostic: what real stored telemetry currently maps to.

    Shows the exact feature vector handed to each engine and, for every engine
    that cannot be satisfied, why. Does not run inference and does not create
    hardware commands.
    """
    device_id = get_settings().default_hardware_device_id
    features = build_features(db, device_id)
    return {
        "deviceId": device_id,
        "availableModules": features.available_modules,
        "wave": features.wave,
        "geomagnetic": features.geomagnetic,
        "communication": features.communication,
        "unavailableReasons": features.reasons,
        # Real measurements that exist but are not fed to any engine, so the
        # gap between what the device reports and what the models accept is
        # visible rather than silent.
        "observed": features.observations,
        "recentPacketCount": len(load_recent_telemetry(db, device_id)),
    }


@router.get("/explanation", summary="Explanation for the most recent fusion result")
def get_latest_explanation(db: Session = Depends(get_db)) -> dict[str, Any]:
    record = history.get_latest(db)
    if record is None:
        raise NotFoundError("No fusion predictions have been run yet.")
    return {
        "overallRisk": record.overall_risk,
        "confidence": record.overall_confidence,
        "contributingFactors": record.contributing_factors,
        "reasoning": record.reasoning,
    }


def _record_to_result(record) -> FusionResult:  # type: ignore[no-untyped-def]
    consistency = record.consistency

    if isinstance(consistency, str):
        consistency = json.loads(consistency)

    return FusionResult(
        overall_risk=record.overall_risk,
        overall_confidence=record.overall_confidence,
        risk_score=record.risk_score,
        risk_trend=record.risk_trend,
        contributing_factors=record.contributing_factors,
        reasoning=record.reasoning,
        recommendations=record.recommendations,
        affected_modules=record.affected_modules,
        module_details=record.module_details,
        consistency=consistency,
        risk_timeline=record.risk_timeline,
        prediction_timestamp=record.prediction_timestamp,
        fusion_latency_ms=record.fusion_latency_ms,
        fusion_strategy=record.fusion_strategy,
    )

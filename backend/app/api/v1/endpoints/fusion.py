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
from app.services.fusion import alert as alert_service
from app.services.fusion import history
from app.services.fusion.orchestrator import run_fusion
from app.services.hardware import service as hardware_service

router = APIRouter(prefix="/fusion", tags=["fusion"])


@router.post("/predict", response_model=FusionResult, summary="Run the Fusion Intelligence Engine")
def predict_fusion(request: FusionPredictRequest, db: Session = Depends(get_db)) -> FusionResult:
    result = run_fusion(request)
    history.log_fusion_result(db, result)
    alert_service.create_alert_from_fusion(db, result)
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


def _record_to_result(record) -> FusionResult:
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
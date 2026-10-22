"""AI inference endpoints for Wave, CV, Geomagnetic, and Communication AI."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ServiceUnavailableError
from app.db.session import get_db
from app.models.communication import CommunicationEvent
from app.models.geomagnetic import GeomagneticMeasurement
from app.schemas.prediction import (
    CommunicationPredictionRequest,
    CommunicationPredictionResponse,
    CVPredictionResponse,
    GeomagneticPredictionRequest,
    GeomagneticPredictionResponse,
    WavePredictionRequest,
    WavePredictionResponse,
)
from app.services.features.communication_features import (
    compute_communication_features,
)
from app.services.features.geomagnetic_model_features import (
    build_geomagnetic_model_features,
)
from app.services.inference import (
    communication_engine,
    cv_engine,
    geomagnetic_engine,
    wave_engine,
)
from app.services.inference.model_loader import ModelNotTrainedError
from app.services.wave_live import build_latest_wave_payload

router = APIRouter(prefix="/predict", tags=["predict"])


@router.post(
    "/wave",
    response_model=WavePredictionResponse,
    summary="Wave anomaly inference",
)
def predict_wave(request: WavePredictionRequest) -> WavePredictionResponse:
    try:
        return wave_engine.predict(request)
    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


@router.post(
    "/wave/live",
    summary="Live Wave anomaly inference from stored NOAA-NDBC observations",
)
def predict_wave_live(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        result = build_latest_wave_payload(db)

        if result is None:
            raise ServiceUnavailableError(
                "No complete real NOAA-NDBC Wave observation is available."
            )

        payload, metadata = result

        prediction = wave_engine.predict(WavePredictionRequest(**payload))

        return {
            **prediction.model_dump(by_alias=True),
            "stationCode": metadata["station_code"],
            "stationName": metadata["station_name"],
            "source": metadata["source"],
            "observationTimestamp": metadata["observation_timestamp"],
            "dataAgeSeconds": metadata["data_age_seconds"],
            "dataStatus": metadata["data_status"],
            "freshnessThresholdSeconds": metadata["freshness_threshold_seconds"],
        }

    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


@router.post(
    "/magnetic",
    response_model=GeomagneticPredictionResponse,
    summary="Geomagnetic anomaly inference",
)
def predict_magnetic(
    request: GeomagneticPredictionRequest,
) -> GeomagneticPredictionResponse:
    try:
        return geomagnetic_engine.predict(request)
    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


@router.post(
    "/magnetic/live",
    response_model=GeomagneticPredictionResponse,
    summary="Live geomagnetic anomaly inference from stored BOU observations",
)
def predict_magnetic_live(
    db: Session = Depends(get_db),
) -> GeomagneticPredictionResponse:
    try:
        measurements = (
            db.execute(
                select(GeomagneticMeasurement)
                .where(
                    GeomagneticMeasurement.source == "INTERMAGNET-BGS",
                    GeomagneticMeasurement.is_fixture.is_(False),
                )
                .order_by(GeomagneticMeasurement.timestamp.desc())
                .limit(60)
            )
            .scalars()
            .all()
        )

        measurements = list(reversed(measurements))

        features = build_geomagnetic_model_features(measurements)

        if features is None:
            raise ServiceUnavailableError(
                "Insufficient or non-continuous geomagnetic history. "
                "A complete 60-observation one-minute BOU window is required."
            )

        request = GeomagneticPredictionRequest(**features)

        return geomagnetic_engine.predict(request)

    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


@router.post(
    "/network",
    response_model=CommunicationPredictionResponse,
    summary="Communication anomaly inference",
)
def predict_network(
    request: CommunicationPredictionRequest,
) -> CommunicationPredictionResponse:
    try:
        return communication_engine.predict(request)
    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


@router.post(
    "/network/live",
    response_model=CommunicationPredictionResponse,
    summary="Live communication anomaly inference from stored events",
)
def predict_network_live(
    station_id: int,
    db: Session = Depends(get_db),
) -> CommunicationPredictionResponse:
    try:
        events = (
            db.execute(
                select(CommunicationEvent)
                .where(CommunicationEvent.station_id == station_id)
                .order_by(
                    CommunicationEvent.timestamp.desc(),
                    CommunicationEvent.id.desc(),
                )
                .limit(20)
            )
            .scalars()
            .all()
        )

        events = list(reversed(events))

        unique_events = []
        seen_timestamps = set()

        for event in events:
            if event.timestamp in seen_timestamps:
                continue

            seen_timestamps.add(event.timestamp)
            unique_events.append(event)

        if len(unique_events) < 2:
            raise ServiceUnavailableError(
                f"Insufficient communication history for station {station_id}. "
                "At least two unique timestamps are required."
            )

        events = unique_events[-5:]

        if len(events) < 2:
            raise ServiceUnavailableError(
                f"Insufficient communication history for station {station_id}. "
                "At least two unique timestamps are required."
            )

        features = compute_communication_features(
            packet_loss_pct=[event.packet_loss_pct for event in events],
            latency_ms=[event.latency_ms for event in events],
            satellite_link_up=[event.satellite_link_up for event in events],
            timestamps=[event.timestamp for event in events],
        )

        latest_event = events[-1]
        latest_features = features[-1]

        if (
            latest_features["message_interval_s"] is None
            or latest_features["message_interval_deviation_s"] is None
        ):
            raise ServiceUnavailableError(
                f"Unable to derive message timing features for station {station_id}."
            )

        request = CommunicationPredictionRequest(
            latency_ms=latest_event.latency_ms,
            packet_loss_pct=latest_event.packet_loss_pct,
            signal_strength_dbm=latest_event.signal_strength_dbm,
            dropout_duration_s=latest_event.dropout_duration_s,
            reliability_score=latest_features["reliability_score"],
            rolling_dropout_rate=latest_features["rolling_dropout_rate"],
            message_interval_s=latest_features["message_interval_s"],
            message_interval_deviation_s=latest_features["message_interval_deviation_s"],
        )

        return communication_engine.predict(request)

    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


@router.post(
    "/cv",
    response_model=CVPredictionResponse,
    summary="Sea-state image classification",
)
async def predict_cv(file: UploadFile = File(...)) -> CVPredictionResponse:
    try:
        image_bytes = await file.read()
        return cv_engine.predict(image_bytes)
    except ModelNotTrainedError as exc:
        raise ServiceUnavailableError(str(exc)) from exc

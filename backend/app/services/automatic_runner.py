"""Automatic ingestion and Fusion runner for Ocean Sentinel."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.communication import CommunicationEvent, CommunicationFeature
from app.models.geomagnetic import GeomagneticMeasurement
from app.models.sensor import SensorMetadata
from app.models.wave import WaveFeature, WaveMeasurement
from app.schemas.fusion import FusionPredictRequest
from app.schemas.hardware import CommandRequest
from app.services.features.geomagnetic_model_features import (
    build_geomagnetic_model_features,
)
from app.services.fusion import alert as alert_service
from app.services.fusion import history
from app.services.fusion.orchestrator import run_fusion
from app.services.hardware import service as hardware_service
from app.services.ingestion.comm_simulator import (
    CommSimulatorConfig,
    event_to_record,
    generate_comm_series,
)
from app.services.ingestion.geomagnetic_ingestion import (
    BOU_LATITUDE,
    BOU_LONGITUDE,
    BOU_STATION_CODE,
    BOU_STATION_NAME,
    fetch_bou_readings,
    reading_to_record as geomagnetic_reading_to_record,
)
from app.services.ingestion.ndbc_client import (
    fetch_station_readings,
    reading_to_record,
)
from app.services.pipeline import (
    run_communication_pipeline,
    run_geomagnetic_pipeline,
    run_wave_pipeline,
)


logger = logging.getLogger(__name__)


# BGS currently provides definitive BOU data through this timestamp.
BGS_LATEST_AVAILABLE = datetime(
    2024,
    12,
    31,
    23,
    59,
    tzinfo=UTC,
)


# The Geo runtime model requires a continuous 60-observation window.
GEOMAGNETIC_INITIAL_WINDOW_HOURS = 2


# Automatic-ingestion station identifiers.
WAVE_STATION_CODE = "46042"
WAVE_STATION_NAME = "Monterey Bay"
WAVE_LATITUDE = 36.785
WAVE_LONGITUDE = -122.398

COMMUNICATION_STATION_CODE = "COMM-AUTO-01"
COMMUNICATION_STATION_NAME = "Automatic Communication Simulator"
COMMUNICATION_LATITUDE = 0.0
COMMUNICATION_LONGITUDE = 0.0


class AutomaticRunner:
    """Run Ocean Sentinel's automatic ingestion and Fusion cycle."""

    def __init__(
        self,
        *,
        interval_seconds: int = 300,
    ) -> None:
        if interval_seconds < 10:
            raise ValueError("interval_seconds must be at least 10 seconds.")

        self.interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        """Start the background loop."""
        if self.is_running:
            logger.warning("Automatic runner is already running.")
            return

        self._stop_event.clear()
        self._task = asyncio.create_task(
            self._run_loop(),
            name="ocean-sentinel-automatic-runner",
        )

        logger.info(
            "Automatic runner started; interval=%s seconds.",
            self.interval_seconds,
        )

    async def stop(self) -> None:
        """Stop the background loop cleanly."""
        if self._task is None:
            return

        logger.info("Stopping automatic runner...")
        self._stop_event.set()

        try:
            await self._task
        finally:
            self._task = None

        logger.info("Automatic runner stopped.")

    async def run_once(self) -> dict[str, Any]:
        """Run one automatic ingestion + Fusion cycle."""
        started = datetime.now(UTC)

        result: dict[str, Any] = {
            "status": "success",
            "started_at": started.isoformat(),
            "completed_at": None,
            "pillars": {},
            "fusion": {},
        }

        logger.info("Starting automatic ingestion and Fusion cycle.")

        await self._run_wave(result)
        await self._run_geomagnetic(result)
        self._run_communication(result)
        self._run_fusion(result)

        completed = datetime.now(UTC)

        result["completed_at"] = completed.isoformat()
        result["duration_seconds"] = (
            completed - started
        ).total_seconds()

        logger.info(
            "Automatic ingestion and Fusion cycle completed in %.2f seconds.",
            result["duration_seconds"],
        )

        return result

    async def _run_wave(
        self,
        result: dict[str, Any],
    ) -> None:
        """Fetch and ingest only new real NOAA/NDBC wave observations."""
        station_code = WAVE_STATION_CODE

        try:
            readings = await fetch_station_readings(
                station_code,
            )

            if not readings:
                raise RuntimeError(
                    f"NDBC returned no readings for station {station_code}."
                )

            db = SessionLocal()

            try:
                station = db.execute(
                    select(SensorMetadata).where(
                        SensorMetadata.station_code == station_code
                    )
                ).scalar_one_or_none()

                latest_stored = None

                if station is not None:
                    latest_stored = db.execute(
                        select(WaveMeasurement.timestamp)
                        .where(
                            WaveMeasurement.station_id == station.id,
                            WaveMeasurement.source == "NOAA-NDBC",
                            WaveMeasurement.is_fixture.is_(False),
                        )
                        .order_by(
                            WaveMeasurement.timestamp.desc()
                        )
                        .limit(1)
                    ).scalar_one_or_none()
            finally:
                db.close()

            if latest_stored is not None:
                new_readings = [
                    reading
                    for reading in readings
                    if reading.timestamp > latest_stored
                ]
            else:
                new_readings = readings

            if not new_readings:
                newest_available = max(
                    reading.timestamp for reading in readings
                )

                result["pillars"]["wave"] = {
                    "status": "no_new_data",
                    "station_code": station_code,
                    "latest_stored_timestamp": (
                        latest_stored.isoformat()
                        if latest_stored is not None
                        else None
                    ),
                    "latest_available_timestamp": (
                        newest_available.isoformat()
                    ),
                }

                logger.info(
                    "No new NOAA/NDBC wave data available: "
                    "stored=%s available=%s",
                    (
                        latest_stored.isoformat()
                        if latest_stored is not None
                        else None
                    ),
                    newest_available.isoformat(),
                )
                return

            raw_records = [
                reading_to_record(
                    station_db_id=0,
                    reading=reading,
                )
                for reading in new_readings
            ]

            db = SessionLocal()

            try:
                run_wave_pipeline(
                    db,
                    station_code=station_code,
                    station_name=WAVE_STATION_NAME,
                    latitude=WAVE_LATITUDE,
                    longitude=WAVE_LONGITUDE,
                    raw_records=raw_records,
                )
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

            oldest_timestamp = min(
                reading.timestamp for reading in new_readings
            )
            newest_timestamp = max(
                reading.timestamp for reading in new_readings
            )

            result["pillars"]["wave"] = {
                "status": "success",
                "station_code": station_code,
                "readings_fetched": len(new_readings),
                "oldest_timestamp": oldest_timestamp.isoformat(),
                "newest_timestamp": newest_timestamp.isoformat(),
            }

            logger.info(
                "Automatic Wave ingestion succeeded: "
                "station=%s new_readings=%s newest=%s",
                station_code,
                len(new_readings),
                newest_timestamp.isoformat(),
            )

        except Exception as exc:
            logger.exception(
                "Automatic Wave ingestion failed."
            )

            result["status"] = "partial_failure"
            result["pillars"]["wave"] = {
                "status": "failed",
                "station_code": station_code,
                "error": str(exc),
            }

    async def _run_geomagnetic(
        self,
        result: dict[str, Any],
    ) -> None:
        """Fetch and ingest the latest available real BOU observations."""
        station_code = BOU_STATION_CODE

        try:
            db = SessionLocal()

            try:
                station = db.execute(
                    select(SensorMetadata).where(
                        SensorMetadata.station_code == station_code
                    )
                ).scalar_one_or_none()

                latest_stored = None

                if station is not None:
                    latest_stored = db.execute(
                        select(GeomagneticMeasurement.timestamp)
                        .where(
                            GeomagneticMeasurement.station_id == station.id,
                            GeomagneticMeasurement.source
                            == "INTERMAGNET-BGS",
                            GeomagneticMeasurement.is_fixture.is_(False),
                        )
                        .order_by(
                            GeomagneticMeasurement.timestamp.desc()
                        )
                        .limit(1)
                    ).scalar_one_or_none()
            finally:
                db.close()

            end = BGS_LATEST_AVAILABLE
            start = end - timedelta(
                hours=GEOMAGNETIC_INITIAL_WINDOW_HOURS
            )

            if latest_stored is not None and latest_stored >= start:
                result["pillars"]["geomagnetic"] = {
                    "status": "no_new_data",
                    "station_code": station_code,
                    "latest_stored_timestamp": (
                        latest_stored.isoformat()
                    ),
                    "latest_available_timestamp": (
                        end.isoformat()
                    ),
                }

                logger.info(
                    "No new BGS geomagnetic data available: "
                    "stored=%s available=%s",
                    latest_stored.isoformat(),
                    end.isoformat(),
                )
                return

            logger.info(
                "Fetching latest available BOU historical window: "
                "%s to %s.",
                start.isoformat(),
                end.isoformat(),
            )

            readings = await fetch_bou_readings(
                start,
                end,
            )

            if not readings:
                raise RuntimeError(
                    "BGS returned no BOU geomagnetic readings "
                    f"for {start.isoformat()} to {end.isoformat()}."
                )

            if latest_stored is not None:
                readings = [
                    reading
                    for reading in readings
                    if reading.timestamp > latest_stored
                ]

            if not readings:
                result["pillars"]["geomagnetic"] = {
                    "status": "no_new_data",
                    "station_code": station_code,
                    "latest_stored_timestamp": (
                        latest_stored.isoformat()
                        if latest_stored is not None
                        else None
                    ),
                    "latest_available_timestamp": (
                        end.isoformat()
                    ),
                }

                logger.info(
                    "All BGS observations in the latest window "
                    "were already stored."
                )
                return

            raw_records = [
                geomagnetic_reading_to_record(
                    station_db_id=0,
                    reading=reading,
                )
                for reading in readings
            ]

            db = SessionLocal()

            try:
                run_geomagnetic_pipeline(
                    db,
                    station_code=station_code,
                    station_name=BOU_STATION_NAME,
                    latitude=BOU_LATITUDE,
                    longitude=BOU_LONGITUDE,
                    raw_records=raw_records,
                )
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

            oldest_timestamp = min(
                reading.timestamp for reading in readings
            )
            newest_timestamp = max(
                reading.timestamp for reading in readings
            )

            result["pillars"]["geomagnetic"] = {
                "status": "success",
                "station_code": station_code,
                "readings_fetched": len(readings),
                "oldest_timestamp": oldest_timestamp.isoformat(),
                "newest_timestamp": newest_timestamp.isoformat(),
            }

            logger.info(
                "Automatic Geomagnetic ingestion succeeded: "
                "station=%s readings=%s newest=%s",
                station_code,
                len(readings),
                newest_timestamp.isoformat(),
            )

        except Exception as exc:
            logger.exception(
                "Automatic Geomagnetic ingestion failed."
            )

            result["status"] = "partial_failure"
            result["pillars"]["geomagnetic"] = {
                "status": "failed",
                "station_code": station_code,
                "error": str(exc),
            }

    def _run_communication(
        self,
        result: dict[str, Any],
    ) -> None:
        """Generate and ingest one communication batch."""
        count = 20
        seed = int(datetime.now(UTC).timestamp())
        start = datetime.now(UTC).replace(microsecond=0)

        try:
            events = generate_comm_series(
                start,
                count,
                CommSimulatorConfig(),
                seed=seed,
            )

            raw_records = [
                event_to_record(
                    station_db_id=0,
                    event=event,
                )
                for event in events
            ]

            db = SessionLocal()

            try:
                run_communication_pipeline(
                    db,
                    station_code=COMMUNICATION_STATION_CODE,
                    station_name=COMMUNICATION_STATION_NAME,
                    latitude=COMMUNICATION_LATITUDE,
                    longitude=COMMUNICATION_LONGITUDE,
                    raw_records=raw_records,
                )

                result["pillars"]["communication"] = {
                    "status": "success",
                    "generated_count": len(raw_records),
                    "seed": seed,
                    "start_timestamp": events[0].timestamp.isoformat(),
                    "end_timestamp": events[-1].timestamp.isoformat(),
                }

            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        except Exception as exc:
            logger.exception(
                "Automatic communication ingestion failed."
            )

            result["status"] = "partial_failure"
            result["pillars"]["communication"] = {
                "status": "failed",
                "error": str(exc),
            }

    def _build_wave_payload(
        self,
        db,
    ) -> dict[str, Any] | None:
        """Build the Wave model payload from the newest complete DB record.

        NOAA can legitimately publish observations with missing wave fields.
        Automatic Fusion therefore selects the newest observation for which
        both the raw model inputs and all engineered model features are
        complete.

        Existing Wave ingestion and feature engineering are intentionally
        left unchanged.
        """
        station = db.execute(
            select(SensorMetadata).where(
                SensorMetadata.station_code == WAVE_STATION_CODE
            )
        ).scalar_one_or_none()

        if station is None:
            return None

        measurements = list(
            db.execute(
                select(WaveMeasurement)
                .where(
                    WaveMeasurement.station_id == station.id,
                    WaveMeasurement.source == "NOAA-NDBC",
                    WaveMeasurement.is_fixture.is_(False),
                )
                .order_by(
                    WaveMeasurement.timestamp.desc(),
                    WaveMeasurement.id.desc(),
                )
                .limit(100)
            ).scalars()
        )

        for measurement in measurements:
            raw_values = [
                measurement.wave_height_m,
                measurement.dominant_wave_period_s,
                measurement.wind_speed_mps,
                measurement.atmospheric_pressure_hpa,
            ]

            if any(value is None for value in raw_values):
                continue

            feature = db.execute(
                select(WaveFeature)
                .where(
                    WaveFeature.station_id == station.id,
                    WaveFeature.timestamp == measurement.timestamp,
                )
                .order_by(WaveFeature.id.desc())
                .limit(1)
            ).scalar_one_or_none()

            if feature is None:
                continue

            feature_values = [
                feature.wave_height_rolling_mean_m,
                feature.wave_height_rolling_std_m,
                feature.wave_energy,
                feature.pressure_trend_hpa_per_hr,
                feature.wind_trend_mps_per_hr,
            ]

            if any(value is None for value in feature_values):
                continue

            logger.info(
                "Using latest complete Wave model input: timestamp=%s",
                measurement.timestamp.isoformat(),
            )

            return {
                "wave_height_m": float(measurement.wave_height_m),
                "dominant_wave_period_s": float(
                    measurement.dominant_wave_period_s
                ),
                "wind_speed_mps": float(
                    measurement.wind_speed_mps
                ),
                "atmospheric_pressure_hpa": float(
                    measurement.atmospheric_pressure_hpa
                ),
                "wave_height_rolling_mean_m": float(
                    feature.wave_height_rolling_mean_m
                ),
                "wave_height_rolling_std_m": float(
                    feature.wave_height_rolling_std_m
                ),
                "wave_energy": float(
                    feature.wave_energy
                ),
                "pressure_trend_hpa_per_hr": float(
                    feature.pressure_trend_hpa_per_hr
                ),
                "wind_trend_mps_per_hr": float(
                    feature.wind_trend_mps_per_hr
                ),
            }

        logger.warning(
            "No complete Wave model input found among the latest "
            "%s NOAA observations.",
            len(measurements),
        )

        return None

    def _build_geomagnetic_payload(
        self,
        db,
    ) -> dict[str, float] | None:
        """Build the Geo model payload using the existing runtime builder."""
        station = db.execute(
            select(SensorMetadata).where(
                SensorMetadata.station_code == BOU_STATION_CODE
            )
        ).scalar_one_or_none()

        if station is None:
            return None

        measurements = list(
            db.execute(
                select(GeomagneticMeasurement)
                .where(
                    GeomagneticMeasurement.station_id == station.id,
                    GeomagneticMeasurement.source
                    == "INTERMAGNET-BGS",
                    GeomagneticMeasurement.is_fixture.is_(False),
                )
                .order_by(
                    GeomagneticMeasurement.timestamp.desc(),
                    GeomagneticMeasurement.id.desc(),
                )
                .limit(60)
            ).scalars()
        )

        if len(measurements) < 60:
            logger.warning(
                "Only %s Geo measurements available; "
                "60 continuous observations are required.",
                len(measurements),
            )
            return None

        return build_geomagnetic_model_features(measurements)

    def _build_communication_payload(
        self,
        db,
    ) -> dict[str, Any] | None:
        """Build the Communication model payload from latest DB records."""
        station = db.execute(
            select(SensorMetadata).where(
                SensorMetadata.station_code
                == COMMUNICATION_STATION_CODE
            )
        ).scalar_one_or_none()

        if station is None:
            return None

        event = db.execute(
            select(CommunicationEvent)
            .where(
                CommunicationEvent.station_id == station.id,
            )
            .order_by(
                CommunicationEvent.timestamp.desc(),
                CommunicationEvent.id.desc(),
            )
            .limit(1)
        ).scalar_one_or_none()

        if event is None:
            return None

        feature = db.execute(
            select(CommunicationFeature)
            .where(
                CommunicationFeature.station_id == station.id,
                CommunicationFeature.timestamp == event.timestamp,
            )
            .order_by(CommunicationFeature.id.desc())
            .limit(1)
        ).scalar_one_or_none()

        if feature is None:
            logger.warning(
                "No CommunicationFeature found for latest event timestamp %s.",
                event.timestamp.isoformat(),
            )
            return None

        required_values = [
            event.latency_ms,
            event.packet_loss_pct,
            event.signal_strength_dbm,
            event.dropout_duration_s,
            feature.reliability_score,
            feature.rolling_dropout_rate,
        ]

        if any(value is None for value in required_values):
            logger.warning(
                "Latest Communication model inputs contain missing values."
            )
            return None

        return {
            "latency_ms": float(event.latency_ms),
            "packet_loss_pct": float(event.packet_loss_pct),
            "signal_strength_dbm": float(event.signal_strength_dbm),
            "dropout_duration_s": float(event.dropout_duration_s),
            "reliability_score": float(
                feature.reliability_score
            ),
            "rolling_dropout_rate": float(
                feature.rolling_dropout_rate
            ),
            "message_interval_s": (
                float(feature.message_interval_s)
                if feature.message_interval_s is not None
                else None
            ),
            "message_interval_deviation_s": (
                float(feature.message_interval_deviation_s)
                if feature.message_interval_deviation_s is not None
                else None
            ),
        }

    def _run_fusion(
        self,
        result: dict[str, Any],
    ) -> None:
        """Run Fusion using the latest available pillar model inputs."""
        db = SessionLocal()

        try:
            wave_payload = self._build_wave_payload(db)
            geomagnetic_payload = self._build_geomagnetic_payload(db)
            communication_payload = self._build_communication_payload(db)

            available_modules = [
                name
                for name, payload in (
                    ("wave", wave_payload),
                    ("geomagnetic", geomagnetic_payload),
                    ("communication", communication_payload),
                )
                if payload is not None
            ]

            if not available_modules:
                raise RuntimeError(
                    "No valid Wave, Geomagnetic, or Communication "
                    "model inputs are available for Fusion."
                )

            fusion_request = FusionPredictRequest(
                wave=wave_payload,
                geomagnetic=geomagnetic_payload,
                communication=communication_payload,
                cv_image_base64=None,
            )

            fusion_result = run_fusion(fusion_request)
            history.log_fusion_result(
                db,
                fusion_result,
            )
            alert_service.create_alert_from_fusion(
                db,
                fusion_result,
            )
            hardware_service.create_command(
                db,
                CommandRequest(
                    device_id=get_settings().default_hardware_device_id,
                    risk_tier=fusion_result.overall_risk,
                    source="fusion",
                ),
            )

            result["fusion"] = {
                "status": "success",
                "available_modules": available_modules,
                "cv_status": "not_available_no_automatic_image_source",
                "overall_risk": fusion_result.overall_risk,
                "risk_score": fusion_result.risk_score,
                "overall_confidence": fusion_result.overall_confidence,
                "prediction_timestamp": (
                    fusion_result.prediction_timestamp.isoformat()
                ),
            }

            logger.info(
                "Automatic Fusion succeeded: modules=%s risk=%s "
                "score=%.4f confidence=%.4f",
                available_modules,
                fusion_result.overall_risk,
                fusion_result.risk_score,
                fusion_result.overall_confidence,
            )

        except Exception as exc:
            db.rollback()

            logger.exception(
                "Automatic Fusion failed."
            )

            result["status"] = "partial_failure"
            result["fusion"] = {
                "status": "failed",
                "error": str(exc),
            }

        finally:
            db.close()

    async def _run_loop(self) -> None:
        """Keep executing automatic cycles until stopped."""
        while not self._stop_event.is_set():
            try:
                await self.run_once()
            except Exception:
                logger.exception(
                    "Automatic ingestion/Fusion cycle failed."
                )

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.interval_seconds,
                )
            except asyncio.TimeoutError:
                continue


async def run_automatic_cycle() -> dict[str, Any]:
    """Execute one automatic ingestion and Fusion cycle."""
    runner = AutomaticRunner()
    return await runner.run_once()


def create_runner(
    *,
    interval_seconds: int = 300,
) -> AutomaticRunner:
    """Create an automatic runner."""
    return AutomaticRunner(
        interval_seconds=interval_seconds,
    )


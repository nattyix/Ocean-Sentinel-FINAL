import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.geomagnetic import GeomagneticMeasurement
from app.schemas.prediction import GeomagneticPredictionRequest
from app.services.features.geomagnetic_model_features import (
    build_geomagnetic_model_features,
)
from app.services.inference.geomagnetic_engine import predict


async def main():
    db = SessionLocal()

    try:
        rows = db.execute(
            select(GeomagneticMeasurement)
            .where(
                GeomagneticMeasurement.source == "INTERMAGNET-BGS"
            )
            .order_by(GeomagneticMeasurement.timestamp.desc())
            .limit(60)
        ).scalars().all()

        rows = list(reversed(rows))

        print("MEASUREMENTS:", len(rows))
        print("FIRST:", rows[0].timestamp if rows else None)
        print("LAST:", rows[-1].timestamp if rows else None)

        features = build_geomagnetic_model_features(rows)

        print("FEATURES BUILT:", features is not None)
        print("FEATURE COUNT:", len(features) if features else 0)
        print("FEATURES:", features)

        if features is None:
            print("ERROR: Could not build the required 9 features.")
            return

        request = GeomagneticPredictionRequest(**features)

        result = predict(request)

        print("MODEL VERSION:", result.model_version)
        print("RISK TIER:", result.risk_tier)
        print("ANOMALY SCORE:", result.anomaly_score)
        print("CONFIDENCE:", result.confidence)
        print("PROCESSING TIME MS:", result.processing_time_ms)
        print("TOP FEATURES:", result.top_contributing_features)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())

"""Data-quality health endpoint — distinct from the liveness /health check.

GET /api/v1/health/data reports whether ingested data passes validation
(non-empty, no duplicate keys, within plausible ranges) — unlike
/api/v1/health, this one does touch the database, since data quality is
meaningless without querying the data.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.dataset import DataQualityReport, QualityCheckResult
from app.services.dataset_status import build_geomagnetic_quality_report, build_wave_quality_report

router = APIRouter(tags=["health"])


@router.get(
    "/health/data",
    response_model=list[DataQualityReport],
    summary="Data quality checks per pillar",
)
def get_data_health(db: Session = Depends(get_db)) -> list[DataQualityReport]:
    reports = [build_wave_quality_report(db), build_geomagnetic_quality_report(db)]

    return [
        DataQualityReport(
            pillar=report.pillar,
            checks=[
                QualityCheckResult(check_name=c.check_name, passed=c.passed, detail=c.detail)
                for c in report.checks
            ],
            all_passed=report.all_passed,
            generated_at=datetime.now(UTC),
        )
        for report in reports
    ]

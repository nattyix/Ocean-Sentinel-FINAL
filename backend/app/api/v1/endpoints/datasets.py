"""Dataset-level status endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.dataset import DatasetsStatus
from app.services.dataset_status import build_datasets_status

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.get("/status", response_model=DatasetsStatus, summary="Row counts and freshness per pillar")
def get_datasets_status(db: Session = Depends(get_db)) -> DatasetsStatus:
    return build_datasets_status(db)

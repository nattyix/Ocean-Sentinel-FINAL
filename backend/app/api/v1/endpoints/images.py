"""Ocean/sea-state image dataset endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.dependencies import page_params
from app.db.session import get_db
from app.models.image import DatasetSplit, OceanImage, SeaStateLabel
from app.schemas.common import Page, PageParams
from app.schemas.image import OceanImageRead

router = APIRouter(prefix="/images", tags=["images"])


@router.get("", response_model=Page[OceanImageRead], summary="List dataset images")
def list_images(
    split: DatasetSplit | None = None,
    label: SeaStateLabel | None = None,
    params: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
) -> Page[OceanImageRead]:
    query = select(OceanImage)
    if split is not None:
        query = query.where(OceanImage.split == split)
    if label is not None:
        query = query.where(OceanImage.label == label)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = (
        db.execute(
            query.order_by(OceanImage.captured_at.desc())
            .offset(params.offset)
            .limit(params.page_size)
        )
        .scalars()
        .all()
    )

    return Page[OceanImageRead](
        items=[OceanImageRead.model_validate(r) for r in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )

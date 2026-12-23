"""AI v2 API: narrative briefs, report comparison explanations, chart recommendations, and grounded Q&A."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, User
from app.services.ai_v2_engine import (
    answer_dataset_question,
    explain_report_comparison,
    generate_narrative_brief,
    recommend_charts,
)
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/ai-v2", tags=["AI Narratives & Q&A"])


class NarrativeReq(BaseModel):
    dataset_id: int
    audience: str = "executive"


class CompareReq(BaseModel):
    dataset_a_id: int
    dataset_b_id: int


class QAReq(BaseModel):
    dataset_id: int
    question: str = Field(min_length=3, max_length=500)


def _get_ds(db: Session, ds_id: int, org_id: int) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.id == ds_id, Dataset.org_id == org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return ds


@router.post("/narrative")
def narrative(payload: NarrativeReq, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    ds = _get_ds(db, payload.dataset_id, current_user.org_id)
    return generate_narrative_brief(ds.name, load_dataset_records(db, ds), payload.audience)


@router.post("/compare")
def compare(payload: CompareReq, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    dsa = _get_ds(db, payload.dataset_a_id, current_user.org_id)
    dsb = _get_ds(db, payload.dataset_b_id, current_user.org_id)
    return explain_report_comparison(dsa.name, load_dataset_records(db, dsa), dsb.name, load_dataset_records(db, dsb))


@router.get("/chart-recommendations/{dataset_id}")
def chart_recs(dataset_id: int, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    ds = _get_ds(db, dataset_id, current_user.org_id)
    return recommend_charts(load_dataset_records(db, ds))


@router.post("/qa")
def dataset_qa(payload: QAReq, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    ds = _get_ds(db, payload.dataset_id, current_user.org_id)
    return answer_dataset_question(ds.name, load_dataset_records(db, ds), payload.question)

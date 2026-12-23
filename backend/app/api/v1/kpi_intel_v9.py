"""Enterprise KPI Intelligence API (v9.0).

Layers governed targets, baseline comparisons, and attainment tracking directly
on top of existing v5.0 SemanticMetric records (no duplicate KPI registry).
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.api.v1.semantic_v5 import _eval_metric
from app.db.session import get_db
from app.models import Dataset, KPITarget, SemanticMetric, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/kpi-intel", tags=["Enterprise KPI Intelligence"])


class KPITargetIn(BaseModel):
    semantic_metric_id: int
    period_label: str = Field(default="Q4-2026", min_length=2, max_length=64)
    target_value: float
    baseline_value: Optional[float] = None
    warning_threshold_pct: float = Field(default=90.0, ge=1.0, le=200.0)


@router.get("/scorecard")
def kpi_scorecard(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    targets = db.query(KPITarget).filter(KPITarget.org_id == current_user.org_id).order_by(KPITarget.id.desc()).all()
    items = []
    for t in targets:
        metric = db.query(SemanticMetric).filter(SemanticMetric.id == t.semantic_metric_id, SemanticMetric.org_id == current_user.org_id).first()
        if not metric:
            continue
        ds = db.query(Dataset).filter(Dataset.id == metric.dataset_id, Dataset.org_id == current_user.org_id).first()
        actual = 0.0
        if ds:
            try:
                actual = float(_eval_metric(load_dataset_records(db, ds), metric.expression)["value"])
            except ValueError:
                actual = 0.0
        attainment_pct = round((actual / t.target_value) * 100.0, 2) if t.target_value else 0.0
        delta_vs_base = round(actual - t.baseline_value, 2) if t.baseline_value is not None else None
        status_val = "on_track" if attainment_pct >= 100.0 else ("at_risk" if attainment_pct >= t.warning_threshold_pct else "off_track")
        items.append({
            "id": t.id,
            "semantic_metric_id": metric.id,
            "metric_name": metric.display_name,
            "expression": metric.expression,
            "version": metric.version,
            "period_label": t.period_label,
            "actual_value": round(actual, 2),
            "target_value": t.target_value,
            "baseline_value": t.baseline_value,
            "delta_vs_baseline": delta_vs_base,
            "attainment_pct": attainment_pct,
            "status": status_val,
            "owner_email": t.owner_email,
        })
    return items


@router.post("/targets", status_code=status.HTTP_201_CREATED)
def upsert_kpi_target(
    payload: KPITargetIn,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    metric = db.query(SemanticMetric).filter(SemanticMetric.id == payload.semantic_metric_id, SemanticMetric.org_id == current_user.org_id).first()
    if not metric:
        raise HTTPException(status_code=404, detail="Semantic metric not found.")
    rec = (
        db.query(KPITarget)
        .filter(KPITarget.org_id == current_user.org_id, KPITarget.semantic_metric_id == metric.id, KPITarget.period_label == payload.period_label)
        .first()
    )
    if rec:
        rec.target_value = payload.target_value
        rec.baseline_value = payload.baseline_value
        rec.warning_threshold_pct = payload.warning_threshold_pct
        rec.owner_email = current_user.email
    else:
        rec = KPITarget(org_id=current_user.org_id, owner_email=current_user.email, **payload.model_dump())
        db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "semantic_metric_id": rec.semantic_metric_id, "period_label": rec.period_label, "target_value": rec.target_value}

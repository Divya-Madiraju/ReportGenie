"""Anomaly Alert Threshold Rules & Predictive Evaluation API (v4.0)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import AnomalyAlertEvent, AnomalyAlertRule, Dataset, Notification, User
from app.services.ai_engine import detect_anomalies
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/alerts-v4", tags=["Anomaly Alerts & Thresholds"])


class AlertRuleIn(BaseModel):
    dataset_id: int
    name: str = Field(min_length=2, max_length=200)
    metric_column: str
    method: str = "zscore"
    threshold_score: float = Field(default=1.5, ge=0.1, le=10.0)
    severity: str = "high"


@router.get("/rules")
def list_alert_rules(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(AnomalyAlertRule).filter(AnomalyAlertRule.org_id == current_user.org_id).order_by(AnomalyAlertRule.created_at.desc()).all()
    return [
        {
            "id": r.id, "dataset_id": r.dataset_id, "name": r.name, "metric_column": r.metric_column,
            "method": r.method, "threshold_score": r.threshold_score, "severity": r.severity,
            "is_enabled": r.is_enabled, "last_evaluated_at": r.last_evaluated_at,
        }
        for r in rows
    ]


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_alert_rule(payload: AlertRuleIn, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    rule = AnomalyAlertRule(org_id=current_user.org_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return {"id": rule.id, "name": rule.name}


@router.post("/rules/{rule_id}/evaluate")
def evaluate_alert_rule(rule_id: int, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    rule = db.query(AnomalyAlertRule).filter(AnomalyAlertRule.id == rule_id, AnomalyAlertRule.org_id == current_user.org_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Alert rule not found.")
    ds = db.query(Dataset).filter(Dataset.id == rule.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Linked dataset not found.")
    try:
        found = detect_anomalies(load_dataset_records(db, ds), rule.metric_column, rule.method)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    max_score = max((a["anomaly_score"] for a in found), default=0.0)
    triggered = len(found) > 0 and max_score >= rule.threshold_score
    rule.last_evaluated_at = datetime.now(timezone.utc)
    event_data = None
    if triggered:
        ev = AnomalyAlertEvent(
            org_id=current_user.org_id, rule_id=rule.id, dataset_id=ds.id,
            anomaly_count=len(found), max_score=round(max_score, 4), severity=rule.severity,
            summary=f"Rule '{rule.name}' triggered: {len(found)} anomalies on '{rule.metric_column}' (max score {max_score:.2f} >= {rule.threshold_score}).",
        )
        db.add(ev)
        db.add(Notification(org_id=current_user.org_id, user_id=current_user.id, title=f"Anomaly Alert: {rule.name}", message=ev.summary, severity="warning", category="anomaly_alert", link="/ai"))
        db.flush()
        event_data = {"event_id": ev.id, "summary": ev.summary}
    db.commit()
    return {"rule_id": rule.id, "triggered": triggered, "anomaly_count": len(found), "max_score": round(max_score, 4), "event": event_data}


@router.get("/events")
def list_alert_events(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(AnomalyAlertEvent).filter(AnomalyAlertEvent.org_id == current_user.org_id).order_by(AnomalyAlertEvent.created_at.desc()).limit(100).all()
    return [
        {"id": e.id, "rule_id": e.rule_id, "dataset_id": e.dataset_id, "anomaly_count": e.anomaly_count, "max_score": e.max_score, "severity": e.severity, "summary": e.summary, "acknowledged": e.acknowledged, "created_at": e.created_at}
        for e in rows
    ]

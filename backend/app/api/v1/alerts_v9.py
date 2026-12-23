"""Intelligent Alerts API (v9.0).

Unified alert ingestion with fingerprint deduplication, acknowledgement, and
escalation directly into existing v6 IncidentRecord & Notification infrastructure.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import IncidentRecord, IntelligentAlert, Notification, User

router = APIRouter(prefix="/intelligent-alerts", tags=["Intelligent Alerts"])


class AlertTriggerIn(BaseModel):
    source: str = Field(default="kpi", pattern="^(kpi|forecast|anomaly|dq)$")
    fingerprint: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=220)
    message: str = ""
    severity: str = Field(default="high", pattern="^(low|medium|high|critical)$")


def _serialize(a: IntelligentAlert) -> dict:
    return {
        "id": a.id,
        "source": a.source,
        "fingerprint": a.fingerprint,
        "title": a.title,
        "message": a.message,
        "severity": a.severity,
        "status": a.status,
        "occurrence_count": a.occurrence_count,
        "incident_id": a.incident_id,
        "acknowledged_by": a.acknowledged_by,
        "last_seen_at": a.last_seen_at,
        "created_at": a.created_at,
    }


@router.get("")
def list_alerts(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(IntelligentAlert).filter(IntelligentAlert.org_id == current_user.org_id).order_by(IntelligentAlert.id.desc()).limit(100).all()
    return [_serialize(a) for a in rows]


@router.post("/trigger", status_code=status.HTTP_201_CREATED)
def trigger_alert(
    payload: AlertTriggerIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    """Deduplicates active alerts sharing the same org+fingerprint."""
    now = datetime.now(timezone.utc)
    existing = (
        db.query(IntelligentAlert)
        .filter(
            IntelligentAlert.org_id == current_user.org_id,
            IntelligentAlert.fingerprint == payload.fingerprint,
            IntelligentAlert.status.in_(["open", "acknowledged"]),
        )
        .first()
    )
    if existing:
        existing.occurrence_count += 1
        existing.last_seen_at = now
        existing.message = payload.message or existing.message
        db.commit()
        return {**_serialize(existing), "deduplicated": True}

    alert = IntelligentAlert(
        org_id=current_user.org_id,
        source=payload.source,
        fingerprint=payload.fingerprint,
        title=payload.title,
        message=payload.message,
        severity=payload.severity,
        status="open",
        occurrence_count=1,
        last_seen_at=now,
    )
    db.add(alert)
    db.add(Notification(org_id=current_user.org_id, user_id=current_user.id, title=f"Alert: {payload.title}", message=payload.message, severity="warning", category=f"{payload.source}_alert"))
    db.commit()
    db.refresh(alert)
    return {**_serialize(alert), "deduplicated": False}


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    alert = db.query(IntelligentAlert).filter(IntelligentAlert.id == alert_id, IntelligentAlert.org_id == current_user.org_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = "acknowledged"
    alert.acknowledged_by = current_user.email
    db.commit()
    return _serialize(alert)


@router.post("/{alert_id}/escalate")
def escalate_alert(
    alert_id: int,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    alert = db.query(IntelligentAlert).filter(IntelligentAlert.id == alert_id, IntelligentAlert.org_id == current_user.org_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    inc = IncidentRecord(
        org_id=current_user.org_id,
        title=f"Escalated Alert: {alert.title}",
        description=f"{alert.message} (occurrences: {alert.occurrence_count})",
        severity=alert.severity,
        source=f"intelligent_alert_{alert.source}",
    )
    db.add(inc)
    db.flush()
    alert.status = "escalated"
    alert.incident_id = inc.id
    db.commit()
    return _serialize(alert)

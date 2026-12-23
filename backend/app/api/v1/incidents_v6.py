"""Enterprise Incident Management & Escalation API (v6.0)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import IncidentRecord, Notification, User

router = APIRouter(prefix="/incidents", tags=["Incident Management"])


class IncidentIn(BaseModel):
    title: str = Field(min_length=2, max_length=220)
    description: str = ""
    severity: str = "high"
    assigned_to_email: str = ""
    source: str = "manual"


class ResolveIn(BaseModel):
    resolution_note: str = ""


@router.get("")
def list_incidents(status_filter: str | None = None, current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    q = db.query(IncidentRecord).filter(IncidentRecord.org_id == current_user.org_id)
    if status_filter:
        q = q.filter(IncidentRecord.status == status_filter)
    rows = q.order_by(IncidentRecord.created_at.desc()).limit(100).all()
    return [
        {
            "id": i.id, "title": i.title, "description": i.description, "severity": i.severity,
            "status": i.status, "assigned_to_email": i.assigned_to_email, "source": i.source,
            "escalation_level": i.escalation_level, "resolution_note": i.resolution_note,
            "resolved_at": i.resolved_at, "created_at": i.created_at,
        }
        for i in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_incident(payload: IncidentIn, current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    inc = IncidentRecord(org_id=current_user.org_id, **payload.model_dump())
    db.add(inc)
    db.add(Notification(org_id=current_user.org_id, user_id=current_user.id, title=f"Incident Created: {inc.title}", message=f"Severity: {inc.severity}", severity="warning", category="incident", link="/incidents"))
    db.commit()
    db.refresh(inc)
    return {"id": inc.id, "status": inc.status, "severity": inc.severity}


@router.post("/{incident_id}/acknowledge")
def acknowledge(incident_id: int, current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    inc = db.query(IncidentRecord).filter(IncidentRecord.id == incident_id, IncidentRecord.org_id == current_user.org_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    inc.status = "acknowledged"
    db.commit()
    return {"id": inc.id, "status": inc.status}


@router.post("/{incident_id}/escalate")
def escalate(incident_id: int, current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    inc = db.query(IncidentRecord).filter(IncidentRecord.id == incident_id, IncidentRecord.org_id == current_user.org_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    inc.escalation_level += 1
    inc.status = "escalated"
    db.commit()
    return {"id": inc.id, "status": inc.status, "escalation_level": inc.escalation_level}


@router.post("/{incident_id}/resolve")
def resolve(incident_id: int, payload: ResolveIn, current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    inc = db.query(IncidentRecord).filter(IncidentRecord.id == incident_id, IncidentRecord.org_id == current_user.org_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    inc.status = "resolved"
    inc.resolution_note = payload.resolution_note
    inc.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": inc.id, "status": inc.status, "resolved_at": inc.resolved_at}

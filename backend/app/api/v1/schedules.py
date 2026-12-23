"""Report scheduling, recipient management, and manual trigger API."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import ReportDefinition, ReportExecutionLog, ReportRecipient, ReportSchedule, User
from app.services.scheduler_service import compute_next_run, run_schedule_now

router = APIRouter(prefix="/schedules", tags=["Scheduling & Distribution"])


class RecipientIn(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    recipient_name: str = ""
    channel: str = "email"


class ScheduleCreate(BaseModel):
    report_id: int
    name: str = Field(min_length=2, max_length=200)
    frequency: str = "daily"
    cron_expression: str = "0 8 * * *"
    timezone: str = "UTC"
    output_formats: List[str] = ["pdf"]
    channels: List[str] = ["in_app"]
    webhook_url: str = ""
    condition: Dict[str, Any] = {}
    recipients: List[RecipientIn] = []


def _serialize_schedule(s: ReportSchedule) -> Dict[str, Any]:
    return {
        "id": s.id,
        "report_id": s.report_id,
        "name": s.name,
        "frequency": s.frequency,
        "cron_expression": s.cron_expression,
        "timezone": s.timezone,
        "output_formats": s.output_formats_json,
        "channels": s.channels_json,
        "webhook_url": s.webhook_url,
        "condition": s.condition_json,
        "is_active": s.is_active,
        "next_run_at": s.next_run_at,
        "last_run_at": s.last_run_at,
        "last_status": s.last_status,
        "recipients": [{"id": r.id, "email": r.email, "recipient_name": r.recipient_name, "channel": r.channel} for r in s.recipients],
    }


@router.get("")
def list_schedules(
    current_user: User = Depends(require_permission("schedules:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ReportSchedule).filter(ReportSchedule.org_id == current_user.org_id).order_by(ReportSchedule.created_at.desc()).all()
    return [_serialize_schedule(s) for s in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreate,
    request: Request,
    current_user: User = Depends(require_permission("schedules:write")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == payload.report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    sched = ReportSchedule(
        org_id=current_user.org_id,
        report_id=payload.report_id,
        name=payload.name,
        frequency=payload.frequency,
        cron_expression=payload.cron_expression,
        timezone=payload.timezone,
        output_formats_json=payload.output_formats,
        channels_json=payload.channels,
        webhook_url=payload.webhook_url,
        condition_json=payload.condition,
        next_run_at=compute_next_run(payload.frequency, payload.timezone),
        created_by=current_user.id,
    )
    db.add(sched)
    db.flush()
    for rec in payload.recipients:
        db.add(ReportRecipient(schedule_id=sched.id, email=rec.email, recipient_name=rec.recipient_name, channel=rec.channel))
    db.commit()
    db.refresh(sched)
    record_audit(db, current_user, "schedule.create", "report_schedule", sched.id, {"frequency": sched.frequency}, request)
    return _serialize_schedule(sched)


@router.post("/{schedule_id}/run")
def trigger_schedule(
    schedule_id: int,
    request: Request,
    current_user: User = Depends(require_permission("schedules:run")),
    db: Session = Depends(get_db),
):
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.org_id == current_user.org_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    res = run_schedule_now(db, sched, triggered_by_user_id=current_user.id)
    record_audit(db, current_user, "schedule.trigger", "report_schedule", sched.id, {"status": res["status"]}, request)
    return res


@router.post("/{schedule_id}/toggle")
def toggle_schedule(
    schedule_id: int,
    current_user: User = Depends(require_permission("schedules:write")),
    db: Session = Depends(get_db),
):
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.org_id == current_user.org_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    sched.is_active = not sched.is_active
    db.commit()
    return _serialize_schedule(sched)


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(
    schedule_id: int,
    current_user: User = Depends(require_permission("schedules:write")),
    db: Session = Depends(get_db),
):
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.org_id == current_user.org_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    db.delete(sched)
    db.commit()


class ScheduleUpdate(BaseModel):
    name: str | None = None
    frequency: str | None = None
    cron_expression: str | None = None
    timezone: str | None = None
    output_formats: List[str] | None = None
    channels: List[str] | None = None


@router.put("/{schedule_id}")
def update_schedule(
    schedule_id: int,
    payload: ScheduleUpdate,
    current_user: User = Depends(require_permission("schedules:write")),
    db: Session = Depends(get_db),
):
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.org_id == current_user.org_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    if payload.name is not None:
        sched.name = payload.name
    if payload.frequency is not None:
        sched.frequency = payload.frequency
    if payload.cron_expression is not None:
        sched.cron_expression = payload.cron_expression
    if payload.timezone is not None:
        sched.timezone = payload.timezone
    if payload.output_formats is not None:
        sched.output_formats_json = payload.output_formats
    if payload.channels is not None:
        sched.channels_json = payload.channels
    sched.next_run_at = compute_next_run(sched.frequency, sched.timezone)
    db.commit()
    return _serialize_schedule(sched)


@router.get("/{schedule_id}/history")
def schedule_history(
    schedule_id: int,
    current_user: User = Depends(require_permission("schedules:read")),
    db: Session = Depends(get_db),
):
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id, ReportSchedule.org_id == current_user.org_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    logs = (
        db.query(ReportExecutionLog)
        .filter(ReportExecutionLog.report_id == sched.report_id)
        .order_by(ReportExecutionLog.id.desc())
        .limit(50)
        .all()
    )
    return [{"id": l.id, "status": l.status, "output_format": l.output_format, "duration_ms": l.duration_ms, "message": l.message, "created_at": l.created_at} for l in logs]

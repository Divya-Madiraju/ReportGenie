"""Automation rules, event execution logs, and user notifications API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_permission
from app.db.session import get_db
from app.models import AutomationExecutionLog, AutomationRule, Notification, User

router = APIRouter(prefix="/automation", tags=["Automation & Notifications"])


class RuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    trigger_type: str
    action_type: str
    condition: Dict[str, Any] = {}
    action_config: Dict[str, Any] = {}
    max_retries: int = 3


@router.get("/rules")
def list_rules(
    current_user: User = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(AutomationRule).filter(AutomationRule.org_id == current_user.org_id).order_by(AutomationRule.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "trigger_type": r.trigger_type,
            "action_type": r.action_type,
            "condition": r.condition_json,
            "action_config": r.action_config_json,
            "is_enabled": r.is_enabled,
            "max_retries": r.max_retries,
            "last_triggered_at": r.last_triggered_at,
        }
        for r in rows
    ]


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: RuleCreate,
    current_user: User = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    rule = AutomationRule(
        org_id=current_user.org_id,
        name=payload.name,
        trigger_type=payload.trigger_type,
        action_type=payload.action_type,
        condition_json=payload.condition,
        action_config_json=payload.action_config,
        max_retries=payload.max_retries,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return {"id": rule.id, "name": rule.name}


@router.post("/rules/{rule_id}/trigger")
def trigger_rule(
    rule_id: int,
    current_user: User = Depends(require_permission("automation:run")),
    db: Session = Depends(get_db),
):
    rule = db.query(AutomationRule).filter(AutomationRule.id == rule_id, AutomationRule.org_id == current_user.org_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    now = datetime.now(timezone.utc)
    rule.last_triggered_at = now
    msg = f"Executed automation rule '{rule.name}' ({rule.trigger_type} -> {rule.action_type})."
    db.add(AutomationExecutionLog(org_id=current_user.org_id, rule_id=rule.id, status="completed", message=msg, payload_json=rule.action_config_json))
    db.add(Notification(org_id=current_user.org_id, user_id=current_user.id, title=f"Automation: {rule.name}", message=msg, severity="info", category="automation", link="/automation"))
    db.commit()
    return {"status": "completed", "message": msg, "triggered_at": now}


@router.post("/rules/{rule_id}/toggle")
def toggle_rule(
    rule_id: int,
    current_user: User = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    rule = db.query(AutomationRule).filter(AutomationRule.id == rule_id, AutomationRule.org_id == current_user.org_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found.")
    rule.is_enabled = not rule.is_enabled
    db.commit()
    return {"id": rule.id, "is_enabled": rule.is_enabled}


@router.get("/logs")
def list_logs(
    current_user: User = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(AutomationExecutionLog).filter(AutomationExecutionLog.org_id == current_user.org_id).order_by(AutomationExecutionLog.created_at.desc()).limit(100).all()
    return [{"id": l.id, "rule_id": l.rule_id, "status": l.status, "message": l.message, "created_at": l.created_at} for l in rows]


@router.get("/notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.org_id == current_user.org_id)
        .order_by(Notification.created_at.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "severity": n.severity,
            "category": n.category,
            "is_read": n.is_read,
            "link": n.link,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.post("/notifications/{notif_id}/read")
def mark_read(notif_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.org_id == current_user.org_id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"ok": True}

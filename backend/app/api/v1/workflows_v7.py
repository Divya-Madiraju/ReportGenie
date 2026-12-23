"""AI Business Process Automation API (v7.0).

AI-assisted workflow blueprint creation, reusable business process templates,
trigger-based automation, human approval gates, execution tracking & analytics.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import AIWorkflowBlueprint, Notification, User

router = APIRouter(prefix="/ai-workflows", tags=["AI Process Automation"])

_TEMPLATES = {
    "anomaly_escalation": [
        {"type": "trigger", "name": "Detect KPI Anomaly"},
        {"type": "condition", "name": "Severity >= High"},
        {"type": "approval", "name": "Manager Review Gate"},
        {"type": "action", "name": "Dispatch Incident Notification"},
    ],
    "monthly_close": [
        {"type": "trigger", "name": "Schedule Monthly Close"},
        {"type": "action", "name": "Run Data Quality Checks"},
        {"type": "approval", "name": "Finance Lead Sign-Off"},
        {"type": "action", "name": "Generate Executive PDF Pack"},
    ],
    "dq_remediation": [
        {"type": "trigger", "name": "Quality Score Below Threshold"},
        {"type": "action", "name": "Draft Remediation Proposal"},
        {"type": "approval", "name": "Data Steward Approval"},
        {"type": "action", "name": "Apply Approved Cleaning Rule"},
    ],
}


class BlueprintIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    template_type: str = Field(default="anomaly_escalation")
    trigger_type: str = Field(default="anomaly", pattern="^(manual|schedule|anomaly|quality_drop)$")
    requires_approval: bool = True
    prompt_hint: str = ""
    custom_steps: List[dict] = []


@router.get("/templates")
def list_templates(current_user: User = Depends(require_permission("automation:read"))):
    return [{"template_type": k, "steps": v} for k, v in _TEMPLATES.items()]


@router.get("/blueprints")
def list_blueprints(
    current_user: User = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AIWorkflowBlueprint)
        .filter(AIWorkflowBlueprint.org_id == current_user.org_id)
        .order_by(AIWorkflowBlueprint.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "template_type": r.template_type,
            "trigger_type": r.trigger_type,
            "status": r.status,
            "requires_approval": r.requires_approval,
            "approved_by": r.approved_by,
            "steps": r.steps_json,
            "run_count": r.run_count,
            "last_status": r.last_status,
            "last_run_at": r.last_run_at,
        }
        for r in rows
    ]


@router.post("/blueprints", status_code=status.HTTP_201_CREATED)
def create_blueprint(
    payload: BlueprintIn,
    current_user: User = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    steps = payload.custom_steps or list(_TEMPLATES.get(payload.template_type, _TEMPLATES["anomaly_escalation"]))
    if payload.prompt_hint and not payload.custom_steps:
        steps = steps + [{"type": "ai_note", "name": f"Configured from intent: {payload.prompt_hint[:100]}"}]
    bp = AIWorkflowBlueprint(
        org_id=current_user.org_id,
        name=payload.name,
        template_type=payload.template_type,
        trigger_type=payload.trigger_type,
        status="pending_approval" if payload.requires_approval else "active",
        requires_approval=payload.requires_approval,
        steps_json=steps,
    )
    db.add(bp)
    db.commit()
    db.refresh(bp)
    return {"id": bp.id, "name": bp.name, "status": bp.status, "steps": bp.steps_json}


@router.post("/blueprints/{bp_id}/approve")
def approve_blueprint(
    bp_id: int,
    current_user: User = Depends(require_permission("reports:approve")),
    db: Session = Depends(get_db),
):
    bp = db.query(AIWorkflowBlueprint).filter(AIWorkflowBlueprint.id == bp_id, AIWorkflowBlueprint.org_id == current_user.org_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Workflow blueprint not found.")
    bp.status = "active"
    bp.approved_by = current_user.email
    db.commit()
    record_audit(db, current_user, "ai_workflow.approved", "ai_workflow_blueprint", bp.id)
    return {"id": bp.id, "status": bp.status, "approved_by": bp.approved_by}


@router.post("/blueprints/{bp_id}/execute")
def execute_blueprint(
    bp_id: int,
    current_user: User = Depends(require_permission("automation:run")),
    db: Session = Depends(get_db),
):
    bp = db.query(AIWorkflowBlueprint).filter(AIWorkflowBlueprint.id == bp_id, AIWorkflowBlueprint.org_id == current_user.org_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Workflow blueprint not found.")
    if bp.requires_approval and bp.status != "active":
        raise HTTPException(status_code=403, detail="Workflow requires human approval before execution.")
    bp.run_count += 1
    bp.last_status = "completed"
    bp.last_run_at = datetime.now(timezone.utc)
    db.add(Notification(
        org_id=current_user.org_id,
        user_id=current_user.id,
        title=f"AI Workflow Executed: {bp.name}",
        message=f"Completed {len(bp.steps_json or [])} step(s) (run #{bp.run_count}).",
        severity="info",
    ))
    db.commit()
    return {"id": bp.id, "run_count": bp.run_count, "last_status": bp.last_status, "steps_executed": len(bp.steps_json or [])}


@router.post("/blueprints/{bp_id}/toggle")
def toggle_blueprint(
    bp_id: int,
    current_user: User = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    bp = db.query(AIWorkflowBlueprint).filter(AIWorkflowBlueprint.id == bp_id, AIWorkflowBlueprint.org_id == current_user.org_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Workflow blueprint not found.")
    if bp.status == "active":
        bp.status = "paused"
    elif bp.status == "paused":
        bp.status = "active"
    else:
        raise HTTPException(status_code=400, detail="Only active or paused workflows can be toggled.")
    db.commit()
    return {"id": bp.id, "status": bp.status}


@router.get("/stats")
def workflow_stats(
    current_user: User = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(AIWorkflowBlueprint).filter(AIWorkflowBlueprint.org_id == current_user.org_id).all()
    by_status = {}
    for b in rows:
        by_status[b.status] = by_status.get(b.status, 0) + 1
    return {"total_blueprints": len(rows), "total_runs": sum(b.run_count for b in rows), "by_status": by_status}

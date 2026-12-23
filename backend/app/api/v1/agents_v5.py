"""Autonomous AI Analytics Agents API: tool catalog, execution, approval checkpoints, and cancellation."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import AIAgentRun, Dataset, User
from app.services.agent_engine import TOOL_REGISTRY, run_agent_workflow
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/agents", tags=["Autonomous AI Agents"])


class AgentRunIn(BaseModel):
    agent_type: str = "dataset_analyst"  # dataset_analyst | report_builder | dashboard_advisor
    dataset_id: int
    goal: str = Field(min_length=4, max_length=1000)
    max_steps: int = Field(default=6, ge=1, le=10)
    requires_approval: bool = False


def _serialize(r: AIAgentRun) -> dict:
    return {
        "id": r.id, "agent_type": r.agent_type, "dataset_id": r.dataset_id, "goal": r.goal,
        "status": r.status, "requires_approval": r.requires_approval, "approved_by_email": r.approved_by_email,
        "steps_trace": r.steps_trace_json, "output": r.output_json, "duration_ms": r.duration_ms, "created_at": r.created_at,
    }


@router.get("/tools")
def list_tools(current_user: User = Depends(require_permission("analytics:read"))):
    return [{"tool": k, "permission": v["permission"], "description": v["description"]} for k, v in TOOL_REGISTRY.items()]


@router.get("/runs")
def list_runs(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(AIAgentRun).filter(AIAgentRun.org_id == current_user.org_id).order_by(AIAgentRun.created_at.desc()).limit(50).all()
    return [_serialize(r) for r in rows]


@router.post("/runs", status_code=status.HTTP_201_CREATED)
def execute_agent(payload: AgentRunIn, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    res = run_agent_workflow(
        agent_type=payload.agent_type,
        dataset_name=ds.name,
        records=load_dataset_records(db, ds),
        user_role=current_user.role,
        max_steps=payload.max_steps,
        requires_approval=payload.requires_approval,
    )
    run = AIAgentRun(
        org_id=current_user.org_id, user_id=current_user.id, agent_type=payload.agent_type,
        dataset_id=ds.id, goal=payload.goal, status=res["status"],
        requires_approval=payload.requires_approval, max_steps=payload.max_steps,
        steps_trace_json=res["steps_trace"], output_json=res["output"], duration_ms=res["duration_ms"],
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    record_audit(db, current_user, "agent.run", "ai_agent_run", run.id, {"type": run.agent_type, "status": run.status})
    return _serialize(run)


@router.post("/runs/{run_id}/approve")
def approve_run(run_id: int, current_user: User = Depends(require_permission("reports:approve")), db: Session = Depends(get_db)):
    run = db.query(AIAgentRun).filter(AIAgentRun.id == run_id, AIAgentRun.org_id == current_user.org_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    run.status = "completed"
    run.approved_by_email = current_user.email
    db.commit()
    return _serialize(run)


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: int, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    run = db.query(AIAgentRun).filter(AIAgentRun.id == run_id, AIAgentRun.org_id == current_user.org_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    run.status = "cancelled"
    db.commit()
    return _serialize(run)

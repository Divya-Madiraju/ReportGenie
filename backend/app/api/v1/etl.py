"""ETL transformation workflow CRUD, preview, and execution API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.connectors.base import _infer_value_type
from app.db.session import get_db
from app.models import Dataset, TransformationStep, TransformationWorkflow, User
from app.services.etl_engine import AVAILABLE_OPERATIONS, execute_pipeline
from app.services.ingestion_engine import ensure_dataset, load_dataset_records, save_dataset_version

router = APIRouter(prefix="/etl", tags=["ETL & Transformations"])


class StepIn(BaseModel):
    operation: str
    config: Dict[str, Any] = {}
    is_enabled: bool = True


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    source_dataset_id: int
    target_dataset_id: Optional[int] = None
    is_reusable: bool = True
    steps: List[StepIn] = []


class PreviewRequest(BaseModel):
    dataset_id: int
    steps: List[StepIn]
    limit: int = 50


@router.get("/operations")
def list_operations(current_user: User = Depends(require_permission("etl:read"))):
    return AVAILABLE_OPERATIONS


@router.get("/workflows")
def list_workflows(
    current_user: User = Depends(require_permission("etl:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(TransformationWorkflow)
        .filter(TransformationWorkflow.org_id == current_user.org_id)
        .order_by(TransformationWorkflow.created_at.desc())
        .all()
    )
    return [
        {
            "id": w.id,
            "name": w.name,
            "description": w.description,
            "source_dataset_id": w.source_dataset_id,
            "target_dataset_id": w.target_dataset_id,
            "last_run_status": w.last_run_status,
            "last_run_at": w.last_run_at,
            "steps": [
                {"id": s.id, "step_order": s.step_order, "operation": s.operation, "config": s.config_json, "is_enabled": s.is_enabled}
                for s in w.steps
            ],
        }
        for w in rows
    ]


@router.post("/workflows", status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    request: Request,
    current_user: User = Depends(require_permission("etl:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.source_dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Source dataset not found.")
    wf = TransformationWorkflow(
        org_id=current_user.org_id,
        source_dataset_id=payload.source_dataset_id,
        target_dataset_id=payload.target_dataset_id,
        name=payload.name,
        description=payload.description,
        is_reusable=payload.is_reusable,
        created_by=current_user.id,
    )
    db.add(wf)
    db.flush()
    for idx, step in enumerate(payload.steps):
        db.add(
            TransformationStep(
                workflow_id=wf.id,
                step_order=idx + 1,
                operation=step.operation,
                config_json=step.config,
                is_enabled=step.is_enabled,
            )
        )
    db.commit()
    db.refresh(wf)
    record_audit(db, current_user, "etl.workflow_create", "etl_workflow", wf.id, {"name": wf.name}, request)
    return {"id": wf.id, "name": wf.name, "step_count": len(wf.steps)}


@router.post("/preview")
def preview_pipeline(
    payload: PreviewRequest,
    current_user: User = Depends(require_permission("etl:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds, limit=500)
    result = execute_pipeline(records, [s.model_dump() for s in payload.steps])
    return {
        "input_rows": result["input_rows"],
        "output_rows": result["output_rows"],
        "columns": result["columns"],
        "steps_executed": result["steps_executed"],
        "preview": result["records"][: payload.limit],
    }


@router.post("/workflows/{workflow_id}/run")
def run_workflow(
    workflow_id: int,
    request: Request,
    current_user: User = Depends(require_permission("etl:run")),
    db: Session = Depends(get_db),
):
    wf = (
        db.query(TransformationWorkflow)
        .filter(TransformationWorkflow.id == workflow_id, TransformationWorkflow.org_id == current_user.org_id)
        .first()
    )
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    src_ds = db.get(Dataset, wf.source_dataset_id)
    if not src_ds:
        raise HTTPException(status_code=404, detail="Source dataset missing.")
    records = load_dataset_records(db, src_ds)
    steps = [{"operation": s.operation, "config": s.config_json, "is_enabled": s.is_enabled} for s in wf.steps]
    result = execute_pipeline(records, steps)

    target_ds = db.get(Dataset, wf.target_dataset_id) if wf.target_dataset_id else None
    if not target_ds:
        target_ds = ensure_dataset(db, current_user.org_id, f"{wf.name} Output", src_ds.data_source_id, "transformed", current_user.id)
        wf.target_dataset_id = target_ds.id

    schema_cols = [
        {"name": col, "type": _infer_value_type([r.get(col) for r in result["records"][:100] if r.get(col) is not None])}
        for col in result["columns"]
    ]
    save_dataset_version(
        db,
        target_ds,
        result["records"],
        schema_cols,
        change_summary=f"ETL workflow '{wf.name}': {result['input_rows']} -> {result['output_rows']} rows",
        user_id=current_user.id,
    )
    wf.last_run_status = "completed"
    wf.last_run_at = datetime.now(timezone.utc)
    db.commit()
    record_audit(db, current_user, "etl.workflow_run", "etl_workflow", wf.id, {"output_rows": result["output_rows"]}, request)
    return {
        "workflow_id": wf.id,
        "target_dataset_id": target_ds.id,
        "input_rows": result["input_rows"],
        "output_rows": result["output_rows"],
        "steps_executed": result["steps_executed"],
    }

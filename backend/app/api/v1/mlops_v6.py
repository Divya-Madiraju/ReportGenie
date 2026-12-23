"""AI Model Lifecycle Management (MLOps) API (v6.0): registry, experiments, promotion, rollback & drift."""

from __future__ import annotations

from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import ModelExperimentRun, ModelRegistryEntry, User

router = APIRouter(prefix="/mlops", tags=["Model Lifecycle Management"])


class RegisterModelIn(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    algorithm: str = "RandomForest"
    task_type: str = "forecasting"
    metrics: Dict = {}


class ExperimentIn(BaseModel):
    params: Dict = {}
    metrics: Dict = {}
    notes: str = ""


@router.get("/models")
def list_models(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.org_id == current_user.org_id).order_by(ModelRegistryEntry.updated_at.desc()).all()
    return [
        {"id": m.id, "name": m.name, "algorithm": m.algorithm, "task_type": m.task_type, "active_version": m.active_version, "previous_version": m.previous_version, "stage": m.stage, "drift_status": m.drift_status, "metrics": m.metrics_json}
        for m in rows
    ]


@router.post("/models", status_code=status.HTTP_201_CREATED)
def register_model(payload: RegisterModelIn, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    m = ModelRegistryEntry(org_id=current_user.org_id, name=payload.name, algorithm=payload.algorithm, task_type=payload.task_type, metrics_json=payload.metrics)
    db.add(m)
    db.flush()
    db.add(ModelExperimentRun(org_id=current_user.org_id, registry_id=m.id, version=1, metrics_json=payload.metrics, notes="Initial registration"))
    db.commit()
    db.refresh(m)
    return {"id": m.id, "name": m.name, "active_version": m.active_version, "stage": m.stage}


@router.post("/models/{model_id}/experiments", status_code=status.HTTP_201_CREATED)
def log_experiment(model_id: int, payload: ExperimentIn, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    m = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.id == model_id, ModelRegistryEntry.org_id == current_user.org_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Model not found.")
    m.previous_version = m.active_version
    m.active_version += 1
    m.metrics_json = payload.metrics
    exp = ModelExperimentRun(org_id=current_user.org_id, registry_id=m.id, version=m.active_version, params_json=payload.params, metrics_json=payload.metrics, notes=payload.notes)
    db.add(exp)
    db.commit()
    return {"registry_id": m.id, "version": m.active_version, "metrics": payload.metrics}


@router.post("/models/{model_id}/promote")
def promote_model(model_id: int, stage: str = "production", current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    m = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.id == model_id, ModelRegistryEntry.org_id == current_user.org_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Model not found.")
    if stage not in {"staging", "production", "archived"}:
        raise HTTPException(status_code=400, detail="Invalid deployment stage.")
    m.stage = stage
    db.commit()
    record_audit(db, current_user, "mlops.promote", "model_registry", m.id, {"stage": stage, "version": m.active_version})
    return {"id": m.id, "stage": m.stage, "active_version": m.active_version}


@router.post("/models/{model_id}/rollback")
def rollback_model(model_id: int, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    m = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.id == model_id, ModelRegistryEntry.org_id == current_user.org_id).first()
    if not m or not m.previous_version:
        raise HTTPException(status_code=400, detail="No previous version available to roll back.")
    m.active_version, m.previous_version = m.previous_version, m.active_version
    db.commit()
    record_audit(db, current_user, "mlops.rollback", "model_registry", m.id, {"active_version": m.active_version})
    return {"id": m.id, "active_version": m.active_version}

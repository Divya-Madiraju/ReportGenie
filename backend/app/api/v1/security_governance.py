"""Advanced Security & Governance API: RLS policies, column masking, retention rules, access reviews."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import (
    AccessReviewRequest,
    ColumnPermission,
    DataRetentionRule,
    Dataset,
    RowLevelPolicy,
    User,
)
from app.services.ingestion_engine import load_dataset_records
from app.services.security_policy import apply_rls_and_masking

router = APIRouter(prefix="/security-policies", tags=["Advanced Security & Policies"])


class RLSIn(BaseModel):
    dataset_id: int
    name: str
    role_name: str
    column_name: str
    operator: str = "eq"
    filter_value: str


class ColumnPermIn(BaseModel):
    dataset_id: int
    role_name: str
    column_name: str
    access_mode: str = "mask"
    mask_strategy: str = "partial"


class RetentionIn(BaseModel):
    resource_type: str
    retain_days: int = 365
    action: str = "archive"


class AccessReviewIn(BaseModel):
    subject_user_id: int
    scope: str = "workspace_access"
    notes: str = ""


class AccessDecisionIn(BaseModel):
    status: str  # certified | revoked
    notes: str = ""


@router.get("/rls")
def list_rls(current_user: User = Depends(require_permission("governance:read")), db: Session = Depends(get_db)):
    rows = db.query(RowLevelPolicy).filter(RowLevelPolicy.org_id == current_user.org_id).all()
    return [{"id": p.id, "dataset_id": p.dataset_id, "name": p.name, "role_name": p.role_name, "column_name": p.column_name, "operator": p.operator, "filter_value": p.filter_value, "is_enabled": p.is_enabled} for p in rows]


@router.post("/rls", status_code=status.HTTP_201_CREATED)
def create_rls(payload: RLSIn, current_user: User = Depends(require_permission("governance:manage")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found in your organization.")
    p = RowLevelPolicy(org_id=current_user.org_id, **payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    record_audit(db, current_user, "security.rls_create", "rls_policy", p.id, payload.model_dump())
    return {"id": p.id}


@router.get("/columns")
def list_col_perms(current_user: User = Depends(require_permission("governance:read")), db: Session = Depends(get_db)):
    rows = db.query(ColumnPermission).filter(ColumnPermission.org_id == current_user.org_id).all()
    return [{"id": c.id, "dataset_id": c.dataset_id, "role_name": c.role_name, "column_name": c.column_name, "access_mode": c.access_mode, "mask_strategy": c.mask_strategy} for c in rows]


@router.post("/columns", status_code=status.HTTP_201_CREATED)
def create_col_perm(payload: ColumnPermIn, current_user: User = Depends(require_permission("governance:manage")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found in your organization.")
    c = ColumnPermission(org_id=current_user.org_id, **payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    record_audit(db, current_user, "security.column_mask_create", "column_permission", c.id, payload.model_dump())
    return {"id": c.id}


@router.get("/preview/{dataset_id}")
def preview_as_role(dataset_id: int, role_name: str = "viewer", current_user: User = Depends(require_permission("governance:read")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds, limit=50)
    rls = [{"role_name": p.role_name, "column_name": p.column_name, "operator": p.operator, "filter_value": p.filter_value, "is_enabled": p.is_enabled} for p in db.query(RowLevelPolicy).filter(RowLevelPolicy.dataset_id == ds.id, RowLevelPolicy.org_id == current_user.org_id).all()]
    cols = [{"role_name": c.role_name, "column_name": c.column_name, "access_mode": c.access_mode, "mask_strategy": c.mask_strategy} for c in db.query(ColumnPermission).filter(ColumnPermission.dataset_id == ds.id, ColumnPermission.org_id == current_user.org_id).all()]
    secured = apply_rls_and_masking(records, role_name, rls, cols)
    return {"role": role_name, "input_rows": len(records), "visible_rows": len(secured), "preview": secured[:20]}


@router.get("/retention")
def list_retention(current_user: User = Depends(require_permission("governance:read")), db: Session = Depends(get_db)):
    rows = db.query(DataRetentionRule).filter(DataRetentionRule.org_id == current_user.org_id).all()
    return [{"id": r.id, "resource_type": r.resource_type, "retain_days": r.retain_days, "action": r.action, "is_enabled": r.is_enabled} for r in rows]


@router.post("/retention", status_code=status.HTTP_201_CREATED)
def create_retention(payload: RetentionIn, current_user: User = Depends(require_permission("governance:manage")), db: Session = Depends(get_db)):
    r = DataRetentionRule(org_id=current_user.org_id, **payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": r.id}


@router.get("/access-reviews")
def list_access_reviews(current_user: User = Depends(require_permission("governance:read")), db: Session = Depends(get_db)):
    rows = db.query(AccessReviewRequest).filter(AccessReviewRequest.org_id == current_user.org_id).order_by(AccessReviewRequest.created_at.desc()).all()
    return [{"id": r.id, "subject_user_id": r.subject_user_id, "scope": r.scope, "status": r.status, "notes": r.notes, "decided_at": r.decided_at} for r in rows]


@router.post("/access-reviews", status_code=status.HTTP_201_CREATED)
def create_access_review(payload: AccessReviewIn, current_user: User = Depends(require_permission("governance:manage")), db: Session = Depends(get_db)):
    r = AccessReviewRequest(org_id=current_user.org_id, **payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": r.id, "status": r.status}


@router.post("/access-reviews/{review_id}/decide")
def decide_access_review(review_id: int, payload: AccessDecisionIn, current_user: User = Depends(require_permission("governance:manage")), db: Session = Depends(get_db)):
    r = db.query(AccessReviewRequest).filter(AccessReviewRequest.id == review_id, AccessReviewRequest.org_id == current_user.org_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Access review not found.")
    if payload.status not in {"certified", "revoked"}:
        raise HTTPException(status_code=400, detail="Status must be 'certified' or 'revoked'.")
    r.status = payload.status
    r.notes = payload.notes
    r.reviewer_id = current_user.id
    r.decided_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": r.id, "status": r.status}

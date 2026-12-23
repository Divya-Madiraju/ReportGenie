"""Privacy-Preserving Analytics API (v8.0).

Reuses existing security_policy.mask_value / apply_rls_and_masking, RowLevelPolicy,
and ColumnPermission. Adds sensitive-column tagging, minimum cohort-size
enforcement, privacy-aware aggregation, and an optional Laplace differential
privacy mechanism with documented epsilon/sensitivity parameters and limitations.
Does NOT claim formal regulatory certification.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import (
    ColumnPermission,
    Dataset,
    PrivacyPolicyRule,
    RowLevelPolicy,
    SensitiveColumnTag,
    User,
)
from app.services.ingestion_engine import load_dataset_records
from app.services.security_policy import apply_rls_and_masking, mask_value

router = APIRouter(prefix="/privacy", tags=["Privacy-Preserving Analytics"])


class TagColumnIn(BaseModel):
    dataset_id: int
    column_name: str = Field(min_length=1, max_length=120)
    classification: str = Field(default="pii", pattern="^(pii|financial|health|confidential|public)$")
    mask_strategy: str = Field(default="partial", pattern="^(partial|redact|hash|email)$")


class PolicyIn(BaseModel):
    dataset_id: int
    min_cohort_size: int = Field(default=5, ge=2, le=500)
    dp_enabled: bool = False
    dp_epsilon: float = Field(default=1.0, gt=0.05, le=20.0)
    dp_sensitivity: float = Field(default=1.0, gt=0.0, le=100000.0)
    notes: str = ""


class PrivacyAggregateIn(BaseModel):
    dataset_id: int
    group_col: str = Field(min_length=1, max_length=120)
    metric_col: str = Field(min_length=1, max_length=120)
    seed: Optional[int] = None


@router.get("/tags")
def list_sensitive_tags(
    dataset_id: Optional[int] = None,
    current_user: User = Depends(require_permission("governance:read")),
    db: Session = Depends(get_db),
):
    q = db.query(SensitiveColumnTag).filter(SensitiveColumnTag.org_id == current_user.org_id)
    if dataset_id is not None:
        q = q.filter(SensitiveColumnTag.dataset_id == dataset_id)
    return [
        {
            "id": t.id,
            "dataset_id": t.dataset_id,
            "column_name": t.column_name,
            "classification": t.classification,
            "mask_strategy": t.mask_strategy,
            "tagged_by": t.tagged_by,
        }
        for t in q.order_by(SensitiveColumnTag.id.desc()).all()
    ]


@router.post("/tags", status_code=status.HTTP_201_CREATED)
def tag_sensitive_column(
    payload: TagColumnIn,
    current_user: User = Depends(require_permission("governance:manage")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    tag = (
        db.query(SensitiveColumnTag)
        .filter(
            SensitiveColumnTag.org_id == current_user.org_id,
            SensitiveColumnTag.dataset_id == ds.id,
            SensitiveColumnTag.column_name == payload.column_name,
        )
        .first()
    )
    if tag:
        tag.classification = payload.classification
        tag.mask_strategy = payload.mask_strategy
        tag.tagged_by = current_user.email
    else:
        tag = SensitiveColumnTag(
            org_id=current_user.org_id,
            dataset_id=ds.id,
            column_name=payload.column_name,
            classification=payload.classification,
            mask_strategy=payload.mask_strategy,
            tagged_by=current_user.email,
        )
        db.add(tag)
    db.commit()
    db.refresh(tag)
    record_audit(db, current_user, "privacy.column_tagged", "sensitive_column_tag", tag.id, payload.model_dump())
    return {"id": tag.id, "column_name": tag.column_name, "classification": tag.classification, "mask_strategy": tag.mask_strategy}


@router.get("/policies")
def list_privacy_policies(
    current_user: User = Depends(require_permission("governance:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(PrivacyPolicyRule).filter(PrivacyPolicyRule.org_id == current_user.org_id).all()
    return [
        {
            "id": p.id,
            "dataset_id": p.dataset_id,
            "min_cohort_size": p.min_cohort_size,
            "dp_enabled": p.dp_enabled,
            "dp_epsilon": p.dp_epsilon,
            "dp_sensitivity": p.dp_sensitivity,
            "notes": p.notes,
        }
        for p in rows
    ]


@router.post("/policies", status_code=status.HTTP_201_CREATED)
def upsert_privacy_policy(
    payload: PolicyIn,
    current_user: User = Depends(require_permission("governance:manage")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    rec = (
        db.query(PrivacyPolicyRule)
        .filter(PrivacyPolicyRule.org_id == current_user.org_id, PrivacyPolicyRule.dataset_id == ds.id)
        .first()
    )
    if rec:
        for k, v in payload.model_dump().items():
            setattr(rec, k, v)
    else:
        rec = PrivacyPolicyRule(org_id=current_user.org_id, **payload.model_dump())
        db.add(rec)
    db.commit()
    db.refresh(rec)
    record_audit(db, current_user, "privacy.policy_updated", "privacy_policy", rec.id, payload.model_dump())
    return {"id": rec.id, "dataset_id": rec.dataset_id, "min_cohort_size": rec.min_cohort_size, "dp_enabled": rec.dp_enabled, "dp_epsilon": rec.dp_epsilon}


@router.get("/preview/{dataset_id}")
def privacy_safe_preview(
    dataset_id: int,
    role_name: Optional[str] = None,
    limit: int = 20,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    effective_role = role_name if (role_name and current_user.role in ("super_admin", "org_admin")) else current_user.role

    records = load_dataset_records(db, ds)[: min(max(limit, 1), 100)]
    rls = [
        {"role_name": p.role_name, "column_name": p.column_name, "operator": p.operator, "filter_value": p.filter_value, "is_enabled": p.is_enabled}
        for p in db.query(RowLevelPolicy).filter(RowLevelPolicy.dataset_id == ds.id, RowLevelPolicy.org_id == current_user.org_id).all()
    ]
    col_perms = [
        {"role_name": c.role_name, "column_name": c.column_name, "access_mode": c.access_mode, "mask_strategy": c.mask_strategy}
        for c in db.query(ColumnPermission).filter(ColumnPermission.dataset_id == ds.id, ColumnPermission.org_id == current_user.org_id).all()
    ]
    masked = apply_rls_and_masking(records, effective_role, rls, col_perms)

    tags = db.query(SensitiveColumnTag).filter(SensitiveColumnTag.org_id == current_user.org_id, SensitiveColumnTag.dataset_id == ds.id).all()
    if effective_role != "super_admin" and tags:
        out = []
        for row in masked:
            nr = dict(row)
            for t in tags:
                if t.column_name in nr and t.classification != "public":
                    nr[t.column_name] = mask_value(nr[t.column_name], t.mask_strategy)
            out.append(nr)
        masked = out

    record_audit(db, current_user, "privacy.preview_accessed", "dataset", ds.id, {"effective_role": effective_role, "rows": len(masked)})
    return {
        "dataset_id": ds.id,
        "effective_role": effective_role,
        "tagged_columns": [t.column_name for t in tags],
        "rows": masked,
    }


@router.post("/aggregate")
def privacy_aware_aggregate(
    payload: PrivacyAggregateIn,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    policy = (
        db.query(PrivacyPolicyRule)
        .filter(PrivacyPolicyRule.org_id == current_user.org_id, PrivacyPolicyRule.dataset_id == ds.id)
        .first()
    )
    min_k = policy.min_cohort_size if policy else 5
    dp_on = policy.dp_enabled if policy else False
    eps = policy.dp_epsilon if policy else 1.0
    sens = policy.dp_sensitivity if policy else 1.0

    records = load_dataset_records(db, ds)
    groups: dict[str, list[float]] = {}
    for row in records:
        g = str(row.get(payload.group_col, "unknown"))
        try:
            v = float(row.get(payload.metric_col))
            if np.isfinite(v):
                groups.setdefault(g, []).append(v)
        except (TypeError, ValueError):
            continue

    rng = np.random.default_rng(payload.seed)
    results = []
    suppressed = 0
    for gname, vals in sorted(groups.items()):
        if len(vals) < min_k:
            suppressed += 1
            continue
        mean_val = float(np.mean(vals))
        noisy_val = mean_val
        if dp_on:
            scale = sens / eps
            noisy_val = float(mean_val + rng.laplace(0.0, scale))
        results.append({
            "group": gname,
            "cohort_size": len(vals),
            "value": round(noisy_val, 3),
            "dp_noise_applied": dp_on,
        })

    record_audit(db, current_user, "privacy.aggregate_queried", "dataset", ds.id, {"min_k": min_k, "dp_enabled": dp_on, "suppressed": suppressed})
    return {
        "dataset_id": ds.id,
        "min_cohort_size": min_k,
        "suppressed_cohorts": suppressed,
        "groups": results,
        "dp_parameters": {
            "enabled": dp_on,
            "mechanism": "laplace" if dp_on else "none",
            "epsilon": eps if dp_on else None,
            "sensitivity": sens if dp_on else None,
        },
        "limitations": (
            "Minimum cohort suppression and optional Laplace noise reduce re-identification risk on single queries only. "
            "Repeated unbounded queries degrade privacy budgets; this is NOT a formal regulatory compliance certification."
        ),
    }

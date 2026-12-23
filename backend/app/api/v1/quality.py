"""Data quality rules, profiling, scoring, and history API."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import DataQualityResult, DataQualityRule, Dataset, User
from app.services.ingestion_engine import load_dataset_records
from app.services.quality_engine import compute_dataset_profile, evaluate_quality_rule

router = APIRouter(prefix="/quality", tags=["Data Quality"])


class QualityRuleCreate(BaseModel):
    dataset_id: int
    name: str = Field(min_length=2, max_length=200)
    rule_type: str
    column_name: str = ""
    params: Dict[str, Any] = {}
    severity: str = "medium"


@router.get("/datasets/{dataset_id}/profile")
def profile_dataset(
    dataset_id: int,
    current_user: User = Depends(require_permission("quality:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    prof = compute_dataset_profile(records, ds.last_refreshed_at)
    ds.quality_score = prof["overall_score"]
    db.commit()
    return prof


@router.get("/rules")
def list_rules(
    dataset_id: int | None = None,
    current_user: User = Depends(require_permission("quality:read")),
    db: Session = Depends(get_db),
):
    q = db.query(DataQualityRule).filter(DataQualityRule.org_id == current_user.org_id)
    if dataset_id:
        q = q.filter(DataQualityRule.dataset_id == dataset_id)
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "name": r.name,
            "rule_type": r.rule_type,
            "column_name": r.column_name,
            "params": r.params_json,
            "severity": r.severity,
            "is_enabled": r.is_enabled,
        }
        for r in q.order_by(DataQualityRule.created_at.desc()).all()
    ]


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: QualityRuleCreate,
    request: Request,
    current_user: User = Depends(require_permission("quality:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    rule = DataQualityRule(
        org_id=current_user.org_id,
        dataset_id=payload.dataset_id,
        name=payload.name,
        rule_type=payload.rule_type,
        column_name=payload.column_name,
        params_json=payload.params,
        severity=payload.severity,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    record_audit(db, current_user, "quality.rule_create", "quality_rule", rule.id, {"type": rule.rule_type}, request)
    return {"id": rule.id, "name": rule.name}


@router.post("/datasets/{dataset_id}/run")
def run_quality_checks(
    dataset_id: int,
    request: Request,
    current_user: User = Depends(require_permission("quality:run")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    prof = compute_dataset_profile(records, ds.last_refreshed_at)
    rules = db.query(DataQualityRule).filter(DataQualityRule.dataset_id == ds.id, DataQualityRule.is_enabled == True).all()
    rule_results = []
    for rule in rules:
        res = evaluate_quality_rule(records, rule.rule_type, rule.column_name, rule.params_json)
        row = DataQualityResult(
            org_id=current_user.org_id,
            dataset_id=ds.id,
            rule_id=rule.id,
            dimension=rule.rule_type,
            passed=res["passed"],
            score=res["score"],
            total_records=res["total_records"],
            failing_records=res["failing_records"],
            details_json=res["details"],
        )
        db.add(row)
        rule_results.append({"rule_id": rule.id, "name": rule.name, "severity": rule.severity, **res})
    ds.quality_score = prof["overall_score"]
    db.commit()
    record_audit(db, current_user, "quality.run", "dataset", ds.id, {"score": prof["overall_score"], "rules_evaluated": len(rules)}, request)
    return {"dataset_id": ds.id, "profile": prof, "rule_results": rule_results}


@router.get("/results")
def list_results(
    dataset_id: int | None = None,
    limit: int = 50,
    current_user: User = Depends(require_permission("quality:read")),
    db: Session = Depends(get_db),
):
    q = db.query(DataQualityResult).filter(DataQualityResult.org_id == current_user.org_id)
    if dataset_id:
        q = q.filter(DataQualityResult.dataset_id == dataset_id)
    rows = q.order_by(DataQualityResult.created_at.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "rule_id": r.rule_id,
            "dimension": r.dimension,
            "passed": r.passed,
            "score": r.score,
            "total_records": r.total_records,
            "failing_records": r.failing_records,
            "details": r.details_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]

"""Intelligent Data Contracts API (v8.0).

Versioned data contracts for datasets: schema/type/nullability/uniqueness and
business-rule constraints, compatibility & breaking-change detection between
versions, approval workflow before publishing breaking changes, and validation
against actual dataset records.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import DataContract, Dataset, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/contracts", tags=["Data Contracts"])


class SchemaRuleIn(BaseModel):
    column: str = Field(min_length=1, max_length=120)
    type: str = Field(default="string", pattern="^(string|number|boolean|any)$")
    nullable: bool = True
    unique: bool = False


class BusinessRuleIn(BaseModel):
    column: str = Field(min_length=1, max_length=120)
    rule: str = Field(pattern="^(min|max|not_empty|regex_non_digits|positive)$")
    value: Optional[Any] = None


class ContractIn(BaseModel):
    dataset_id: int
    name: str = Field(min_length=2, max_length=200)
    schema_rules: List[SchemaRuleIn] = []
    business_rules: List[BusinessRuleIn] = []
    sla_freshness_hours: int = Field(default=24, ge=1, le=720)
    change_note: str = ""


class ApproveContractIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")


def _compare_schemas(old_rules: list, new_rules: list) -> dict:
    old_map = {r["column"]: r for r in old_rules}
    new_map = {r["column"]: r for r in new_rules}
    removed = sorted(set(old_map) - set(new_map))
    added = sorted(set(new_map) - set(old_map))
    breaking: List[str] = []
    non_breaking: List[str] = []

    for col in removed:
        breaking.append(f"Removed column '{col}'")
    for col in added:
        if not new_map[col].get("nullable", True):
            breaking.append(f"Added non-nullable column '{col}'")
        else:
            non_breaking.append(f"Added nullable column '{col}'")
    for col in sorted(set(old_map) & set(new_map)):
        o, n = old_map[col], new_map[col]
        if o.get("type") != n.get("type") and o.get("type") != "any":
            breaking.append(f"Changed type of '{col}' from {o.get('type')} to {n.get('type')}")
        if o.get("nullable", True) and not n.get("nullable", True):
            breaking.append(f"Tightened nullability of '{col}' to non-nullable")
        if not o.get("unique", False) and n.get("unique", False):
            breaking.append(f"Added uniqueness constraint on '{col}'")

    return {
        "compatible": len(breaking) == 0,
        "has_breaking_change": len(breaking) > 0,
        "breaking_changes": breaking,
        "non_breaking_changes": non_breaking,
    }


def _matches_type(val: Any, expected: str) -> bool:
    if expected == "any" or val is None:
        return True
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if expected == "string":
        return isinstance(val, str)
    return True


def _serialize(c: DataContract) -> dict:
    return {
        "id": c.id,
        "dataset_id": c.dataset_id,
        "name": c.name,
        "version": c.version,
        "owner_email": c.owner_email,
        "status": c.status,
        "has_breaking_change": c.has_breaking_change,
        "breaking_summary": c.breaking_summary,
        "schema_rules": c.schema_rules_json,
        "business_rules": c.business_rules_json,
        "sla_freshness_hours": c.sla_freshness_hours,
        "approved_by": c.approved_by,
        "published_at": c.published_at,
        "change_note": c.change_note,
        "created_at": c.created_at,
    }


@router.get("")
def list_contracts(
    dataset_id: Optional[int] = None,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    q = db.query(DataContract).filter(DataContract.org_id == current_user.org_id)
    if dataset_id is not None:
        q = q.filter(DataContract.dataset_id == dataset_id)
    return [_serialize(c) for c in q.order_by(DataContract.id.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_contract_version(
    payload: ContractIn,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    latest = (
        db.query(DataContract)
        .filter(DataContract.org_id == current_user.org_id, DataContract.dataset_id == ds.id, DataContract.name == payload.name)
        .order_by(DataContract.version.desc())
        .first()
    )
    new_rules = [r.model_dump() for r in payload.schema_rules]
    biz_rules = [r.model_dump() for r in payload.business_rules]
    version = (latest.version + 1) if latest else 1
    breaking = False
    summary = ""
    if latest:
        diff = _compare_schemas(latest.schema_rules_json or [], new_rules)
        breaking = diff["has_breaking_change"]
        summary = "; ".join(diff["breaking_changes"])

    c = DataContract(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        name=payload.name,
        version=version,
        owner_email=current_user.email,
        status="pending_approval" if breaking else "draft",
        has_breaking_change=breaking,
        breaking_summary=summary,
        schema_rules_json=new_rules,
        business_rules_json=biz_rules,
        sla_freshness_hours=payload.sla_freshness_hours,
        change_note=payload.change_note,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    record_audit(db, current_user, "contract.created", "data_contract", c.id, {"version": version, "breaking": breaking})
    return _serialize(c)


@router.get("/compare")
def compare_contracts(
    contract_a_id: int,
    contract_b_id: int,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    a = db.query(DataContract).filter(DataContract.id == contract_a_id, DataContract.org_id == current_user.org_id).first()
    b = db.query(DataContract).filter(DataContract.id == contract_b_id, DataContract.org_id == current_user.org_id).first()
    if not a or not b:
        raise HTTPException(status_code=404, detail="One or both contracts not found.")
    return {
        "from_version": a.version,
        "to_version": b.version,
        **_compare_schemas(a.schema_rules_json or [], b.schema_rules_json or []),
    }


@router.post("/{contract_id}/approve")
def approve_contract(
    contract_id: int,
    payload: ApproveContractIn,
    current_user: User = Depends(require_permission("governance:manage")),
    db: Session = Depends(get_db),
):
    c = db.query(DataContract).filter(DataContract.id == contract_id, DataContract.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Contract not found.")
    if payload.decision == "reject":
        c.status = "deprecated"
    else:
        c.status = "published"
        c.approved_by = current_user.email
        c.published_at = datetime.now(timezone.utc)
    db.commit()
    record_audit(db, current_user, f"contract.{payload.decision}d", "data_contract", c.id, {"status": c.status})
    return _serialize(c)


@router.post("/{contract_id}/publish")
def publish_contract(
    contract_id: int,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    c = db.query(DataContract).filter(DataContract.id == contract_id, DataContract.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Contract not found.")
    if c.has_breaking_change and not c.approved_by:
        raise HTTPException(status_code=403, detail="Breaking contract changes require governance approval before publishing.")
    c.status = "published"
    c.published_at = datetime.now(timezone.utc)
    db.commit()
    record_audit(db, current_user, "contract.published", "data_contract", c.id)
    return _serialize(c)


@router.post("/{contract_id}/validate")
def validate_dataset_against_contract(
    contract_id: int,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    c = db.query(DataContract).filter(DataContract.id == contract_id, DataContract.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Contract not found.")
    ds = db.query(Dataset).filter(Dataset.id == c.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Linked dataset not found.")

    records = load_dataset_records(db, ds)
    violations: List[dict] = []

    for rule in c.schema_rules_json or []:
        col = rule["column"]
        expected = rule.get("type", "any")
        nullable = rule.get("nullable", True)
        unique = rule.get("unique", False)
        seen = set()
        null_cnt = 0
        type_bad = 0
        dup_cnt = 0
        for row in records:
            v = row.get(col)
            if v is None or v == "":
                null_cnt += 1
                continue
            if not _matches_type(v, expected):
                type_bad += 1
            if unique:
                key = str(v)
                if key in seen:
                    dup_cnt += 1
                seen.add(key)
        if not nullable and null_cnt > 0:
            violations.append({"column": col, "rule": "not_null", "count": null_cnt})
        if type_bad > 0:
            violations.append({"column": col, "rule": f"type:{expected}", "count": type_bad})
        if unique and dup_cnt > 0:
            violations.append({"column": col, "rule": "unique", "count": dup_cnt})

    for br in c.business_rules_json or []:
        col = br["column"]
        rname = br["rule"]
        target = br.get("value")
        bad = 0
        for row in records:
            v = row.get(col)
            if rname == "not_empty" and (v is None or str(v).strip() == ""):
                bad += 1
            elif rname == "positive":
                try:
                    if float(v) <= 0:
                        bad += 1
                except (TypeError, ValueError):
                    bad += 1
            elif rname == "min" and target is not None:
                try:
                    if float(v) < float(target):
                        bad += 1
                except (TypeError, ValueError):
                    bad += 1
            elif rname == "max" and target is not None:
                try:
                    if float(v) > float(target):
                        bad += 1
                except (TypeError, ValueError):
                    bad += 1
        if bad > 0:
            violations.append({"column": col, "rule": f"business:{rname}", "count": bad})

    passed = len(violations) == 0
    return {
        "contract_id": c.id,
        "dataset_id": ds.id,
        "rows_checked": len(records),
        "passed": passed,
        "violation_count": len(violations),
        "violations": violations,
    }

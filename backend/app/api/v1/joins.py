"""Cross-Dataset Visual Join Designer API: preview, schema validation, query plan, saved joins."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, SavedJoinConfig, User
from app.services.ingestion_engine import load_dataset_records
from app.services.join_engine import execute_visual_join

router = APIRouter(prefix="/joins", tags=["Visual Join Engine"])


class JoinClauseIn(BaseModel):
    right_dataset_id: int
    join_type: str = "inner"  # inner | left | right | full
    left_key: str
    right_key: str


class JoinExecuteIn(BaseModel):
    name: str = "Ad-hoc Join"
    base_dataset_id: int
    joins: List[JoinClauseIn]
    save: bool = False
    limit: int = 50


@router.get("")
def list_saved_joins(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(SavedJoinConfig).filter(SavedJoinConfig.org_id == current_user.org_id).order_by(SavedJoinConfig.created_at.desc()).all()
    return [
        {"id": r.id, "name": r.name, "base_dataset_id": r.base_dataset_id, "joins": r.joins_json, "last_row_count": r.last_row_count, "last_duration_ms": r.last_duration_ms}
        for r in rows
    ]


@router.post("/preview")
def preview_or_save_join(payload: JoinExecuteIn, current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    base_ds = db.query(Dataset).filter(Dataset.id == payload.base_dataset_id, Dataset.org_id == current_user.org_id).first()
    if not base_ds:
        raise HTTPException(status_code=404, detail="Base dataset not found.")
    base_rows = load_dataset_records(db, base_ds)
    resolved_joins = []
    for cl in payload.joins:
        rds = db.query(Dataset).filter(Dataset.id == cl.right_dataset_id, Dataset.org_id == current_user.org_id).first()
        if not rds:
            raise HTTPException(status_code=404, detail=f"Right dataset #{cl.right_dataset_id} not found.")
        resolved_joins.append({
            "right_name": rds.name,
            "right_records": load_dataset_records(db, rds),
            "join_type": cl.join_type,
            "left_key": cl.left_key,
            "right_key": cl.right_key,
        })
    try:
        res = execute_visual_join(base_ds.name, base_rows, resolved_joins, limit=min(payload.limit, 250))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if payload.save:
        saved = SavedJoinConfig(
            org_id=current_user.org_id, name=payload.name, base_dataset_id=base_ds.id,
            joins_json=[c.model_dump() for c in payload.joins],
            last_row_count=res["total_rows"], last_duration_ms=res["duration_ms"],
            created_by=current_user.id,
        )
        db.add(saved)
        db.commit()
        db.refresh(saved)
        res["saved_id"] = saved.id
    return res

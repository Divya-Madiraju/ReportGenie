"""Dataset exploration, schema management, inline upload, and versioning API."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.connectors.base import _infer_value_type
from app.db.session import get_db
from app.models import Dataset, DatasetSchema, DatasetVersion, User
from app.services.ingestion_engine import ensure_dataset, load_dataset_records, save_dataset_version
from app.services.quality_engine import compute_dataset_profile

router = APIRouter(prefix="/datasets", tags=["Datasets"])


class InlineDatasetCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category: str = "general"
    description: str = ""
    records: List[Dict[str, Any]] = []


def _serialize_ds(ds: Dataset) -> Dict[str, Any]:
    return {
        "id": ds.id,
        "org_id": ds.org_id,
        "data_source_id": ds.data_source_id,
        "name": ds.name,
        "slug": ds.slug,
        "category": ds.category,
        "description": ds.description,
        "row_count": ds.row_count,
        "column_count": ds.column_count,
        "current_version": ds.current_version,
        "quality_score": ds.quality_score,
        "tags": ds.tags_json,
        "last_refreshed_at": ds.last_refreshed_at,
        "created_at": ds.created_at,
    }


@router.get("")
def list_datasets(
    category: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 200,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Dataset).filter(Dataset.org_id == current_user.org_id)
    if category:
        query = query.filter(Dataset.category == category)
    if q:
        query = query.filter(Dataset.name.ilike(f"%{q.strip()}%"))
    return [_serialize_ds(d) for d in query.order_by(Dataset.updated_at.desc()).limit(min(max(limit, 1), 500)).all()]


@router.get("/summary")
def dataset_sql_summary(
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    from sqlalchemy import func
    cnt, total_rows, avg_q = (
        db.query(
            func.count(Dataset.id),
            func.coalesce(func.sum(Dataset.row_count), 0),
            func.coalesce(func.avg(Dataset.quality_score), 0.0),
        )
        .filter(Dataset.org_id == current_user.org_id)
        .one()
    )
    return {"dataset_count": int(cnt), "total_rows": int(total_rows), "avg_quality_score": round(float(avg_q), 2)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_dataset_inline(
    payload: InlineDatasetCreate,
    request: Request,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    ds = ensure_dataset(db, current_user.org_id, payload.name, None, payload.category, current_user.id)
    ds.description = payload.description
    if payload.records:
        keys = list({k for r in payload.records[:200] for k in r.keys()})
        schema = [{"name": k, "type": _infer_value_type([r.get(k) for r in payload.records[:100] if r.get(k) is not None])} for k in keys]
        save_dataset_version(db, ds, payload.records, schema, "Inline dataset creation", current_user.id)
        prof = compute_dataset_profile(payload.records, ds.last_refreshed_at)
        ds.quality_score = prof["overall_score"]
    db.commit()
    db.refresh(ds)
    record_audit(db, current_user, "dataset.create", "dataset", ds.id, {"rows": ds.row_count}, request)
    return _serialize_ds(ds)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    name: str = Form(...),
    category: str = Form("uploaded"),
    file: UploadFile = File(...),
    request: Request = None,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    fname = (file.filename or "").lower()
    if fname.endswith(".json"):
        raw = json.loads(content.decode("utf-8"))
        records = raw if isinstance(raw, list) else [raw]
    elif fname.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        records = [dict(r) for r in reader]
    else:
        raise HTTPException(status_code=400, detail="Upload CSV or JSON files directly here (or use Data Sources for Excel/XML).")
    if not records:
        raise HTTPException(status_code=400, detail="Uploaded file contains no records.")
    ds = ensure_dataset(db, current_user.org_id, name, None, category, current_user.id)
    keys = list(records[0].keys())
    schema = [{"name": k, "type": _infer_value_type([r.get(k) for r in records[:100] if r.get(k) is not None])} for k in keys]
    save_dataset_version(db, ds, records, schema, f"Uploaded from {file.filename}", current_user.id)
    prof = compute_dataset_profile(records, ds.last_refreshed_at)
    ds.quality_score = prof["overall_score"]
    db.commit()
    db.refresh(ds)
    record_audit(db, current_user, "dataset.upload", "dataset", ds.id, {"filename": file.filename, "rows": len(records)}, request)
    return _serialize_ds(ds)


@router.get("/{dataset_id}")
def get_dataset(
    dataset_id: int,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    schema = (
        db.query(DatasetSchema)
        .filter(DatasetSchema.dataset_id == ds.id, DatasetSchema.version == ds.current_version)
        .first()
    )
    versions = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == ds.id)
        .order_by(DatasetVersion.version.desc())
        .all()
    )
    out = _serialize_ds(ds)
    out["schema"] = schema.columns_json if schema else []
    out["versions"] = [
        {"version": v.version, "row_count": v.row_count, "checksum": v.checksum[:12], "change_summary": v.change_summary, "created_at": v.created_at}
        for v in versions
    ]
    return out


@router.get("/{dataset_id}/records")
def get_dataset_records(
    dataset_id: int,
    page: int = 1,
    page_size: int = 50,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    size = min(max(page_size, 1), 250)
    all_rows = load_dataset_records(db, ds)
    start = (max(page, 1) - 1) * size
    return {
        "dataset_id": ds.id,
        "page": max(page, 1),
        "page_size": size,
        "total": len(all_rows),
        "records": all_rows[start:start + size],
    }


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: int,
    request: Request,
    current_user: User = Depends(require_permission("datasets:delete")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    db.delete(ds)
    db.commit()
    record_audit(db, current_user, "dataset.delete", "dataset", dataset_id, request=request)

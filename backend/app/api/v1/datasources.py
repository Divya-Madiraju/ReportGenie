"""Data source management, connector catalog, file upload, and live connection testing API."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.connectors.registry import registry
from app.core.config import settings
from app.core.security import decrypt_json, encrypt_json, mask_sensitive_dict
from app.db.session import get_db
from app.models import ConnectionCredential, ConnectorConfig, DataSource, User

router = APIRouter(prefix="/datasources", tags=["Data Sources"])


class DataSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    source_type: str
    description: str = ""
    refresh_interval_minutes: int = 60
    config: Dict[str, Any] = {}
    credentials: Dict[str, Any] = {}
    auth_type: str = "none"


class DataSourceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None
    refresh_interval_minutes: Optional[int] = None
    config: Optional[Dict[str, Any]] = None
    credentials: Optional[Dict[str, Any]] = None


def _serialize_source(ds: DataSource) -> Dict[str, Any]:
    cfg = ds.connector_config.config_json if ds.connector_config else {}
    return {
        "id": ds.id,
        "org_id": ds.org_id,
        "name": ds.name,
        "source_type": ds.source_type,
        "description": ds.description,
        "is_enabled": ds.is_enabled,
        "status": ds.status,
        "refresh_interval_minutes": ds.refresh_interval_minutes,
        "last_checked_at": ds.last_checked_at,
        "last_success_at": ds.last_success_at,
        "failure_count": ds.failure_count,
        "last_error": ds.last_error,
        "config": mask_sensitive_dict(cfg),
        "auth_type": ds.credential.auth_type if ds.credential else "none",
        "created_at": ds.created_at,
    }


@router.get("/catalog")
def list_connector_catalog(current_user: User = Depends(require_permission("datasources:read"))):
    return registry.list_catalog()


@router.get("")
def list_data_sources(
    current_user: User = Depends(require_permission("datasources:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(DataSource).filter(DataSource.org_id == current_user.org_id).order_by(DataSource.created_at.desc()).all()
    return [_serialize_source(r) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_data_source(
    payload: DataSourceCreate,
    request: Request,
    current_user: User = Depends(require_permission("datasources:write")),
    db: Session = Depends(get_db),
):
    try:
        registry.get(payload.source_type)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    ds = DataSource(
        org_id=current_user.org_id,
        name=payload.name,
        source_type=payload.source_type,
        description=payload.description,
        refresh_interval_minutes=payload.refresh_interval_minutes,
        created_by=current_user.id,
    )
    db.add(ds)
    db.flush()
    db.add(ConnectorConfig(data_source_id=ds.id, config_json=payload.config))
    db.add(
        ConnectionCredential(
            data_source_id=ds.id,
            auth_type=payload.auth_type,
            encrypted_payload=encrypt_json(payload.credentials) if payload.credentials else "",
        )
    )
    db.commit()
    db.refresh(ds)
    record_audit(db, current_user, "datasource.create", "data_source", ds.id, {"type": ds.source_type}, request)
    return _serialize_source(ds)


@router.patch("/{source_id}")
def update_data_source(
    source_id: int,
    payload: DataSourceUpdate,
    request: Request,
    current_user: User = Depends(require_permission("datasources:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(DataSource).filter(DataSource.id == source_id, DataSource.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Data source not found.")
    for field in ("name", "description", "is_enabled", "refresh_interval_minutes"):
        val = getattr(payload, field)
        if val is not None:
            setattr(ds, field, val)
    if payload.config is not None and ds.connector_config:
        ds.connector_config.config_json = payload.config
    if payload.credentials is not None and ds.credential:
        ds.credential.encrypted_payload = encrypt_json(payload.credentials)
    db.commit()
    db.refresh(ds)
    record_audit(db, current_user, "datasource.update", "data_source", ds.id, request=request)
    return _serialize_source(ds)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_data_source(
    source_id: int,
    request: Request,
    current_user: User = Depends(require_permission("datasources:delete")),
    db: Session = Depends(get_db),
):
    ds = db.query(DataSource).filter(DataSource.id == source_id, DataSource.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Data source not found.")
    db.delete(ds)
    db.commit()
    record_audit(db, current_user, "datasource.delete", "data_source", source_id, request=request)


@router.post("/{source_id}/test")
def test_data_source(
    source_id: int,
    current_user: User = Depends(require_permission("datasources:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(DataSource).filter(DataSource.id == source_id, DataSource.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Data source not found.")
    cfg = ds.connector_config.config_json if ds.connector_config else {}
    creds = decrypt_json(ds.credential.encrypted_payload) if ds.credential and ds.credential.encrypted_payload else {}
    connector = registry.create(ds.source_type, cfg, creds)
    result = connector.test_connection()
    now = datetime.now(timezone.utc)
    ds.last_checked_at = now
    if result.ok:
        ds.status = "connected"
        ds.last_success_at = now
        ds.last_error = ""
    else:
        ds.status = "error"
        ds.failure_count += 1
        ds.last_error = result.message
    db.commit()
    return {
        "ok": result.ok,
        "message": result.message,
        "latency_ms": result.latency_ms,
        "detected_schema": result.detected_schema,
        "sample_row_count": result.sample_row_count,
    }


@router.post("/upload-file")
async def upload_source_file(
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("datasources:write")),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file extension '{ext}'.")
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds size limit.")
    safe_name = f"{current_user.org_id}_{uuid.uuid4().hex[:10]}{ext}"
    dest = settings.storage_path / "uploads" / safe_name
    dest.write_bytes(content)
    return {"filename": file.filename, "stored_path": str(dest), "size_bytes": len(content), "extension": ext}

"""v3.0 Enterprise Operations API: JSON backups w/ SHA-256 verification, report edit draft locks, and collaboration feed."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    BackupRecord,
    CollaborationActivity,
    Dashboard,
    DataSource,
    Dataset,
    ReportDefinition,
    ReportDraftLock,
    User,
)

router = APIRouter(prefix="/ops-v3", tags=["Backups & Collaborative Locking"])


class BackupCreateIn(BaseModel):
    backup_name: str = "org_metadata_snapshot"


class LockAcquireIn(BaseModel):
    report_id: int
    base_version: int = 1
    ttl_minutes: int = 15


@router.get("/backups")
def list_backups(current_user: User = Depends(require_permission("org:manage")), db: Session = Depends(get_db)):
    rows = db.query(BackupRecord).filter(BackupRecord.org_id == current_user.org_id).order_by(BackupRecord.created_at.desc()).all()
    return [
        {"id": b.id, "backup_name": b.backup_name, "size_bytes": b.size_bytes, "checksum_sha256": b.checksum_sha256[:16], "table_counts": b.table_counts_json, "status": b.status, "created_at": b.created_at}
        for b in rows
    ]


@router.post("/backups", status_code=status.HTTP_201_CREATED)
def create_backup(payload: BackupCreateIn, current_user: User = Depends(require_permission("org:manage")), db: Session = Depends(get_db)):
    oid = current_user.org_id
    sources = db.query(DataSource).filter(DataSource.org_id == oid).all()
    datasets = db.query(Dataset).filter(Dataset.org_id == oid).all()
    reports = db.query(ReportDefinition).filter(ReportDefinition.org_id == oid).all()
    dashboards = db.query(Dashboard).filter(Dashboard.org_id == oid).all()

    snapshot = {
        "org_id": oid,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data_sources": [{"id": s.id, "name": s.name, "type": s.source_type} for s in sources],
        "datasets": [{"id": d.id, "name": d.name, "row_count": d.row_count} for d in datasets],
        "reports": [{"id": r.id, "name": r.name, "version": r.current_version, "config": r.config_json} for r in reports],
        "dashboards": [{"id": d.id, "name": d.name} for d in dashboards],
    }
    raw = json.dumps(snapshot, indent=2).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    bdir = settings.storage_path / "backups"
    bdir.mkdir(parents=True, exist_ok=True)
    fpath = bdir / f"{payload.backup_name}_{uuid.uuid4().hex[:8]}.json"
    fpath.write_bytes(raw)
    counts = {"data_sources": len(sources), "datasets": len(datasets), "reports": len(reports), "dashboards": len(dashboards)}
    rec = BackupRecord(org_id=oid, backup_name=payload.backup_name, file_path=str(fpath), size_bytes=len(raw), checksum_sha256=digest, table_counts_json=counts, status="completed")
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "size_bytes": rec.size_bytes, "checksum_sha256": digest, "table_counts": counts}


@router.post("/locks/acquire")
def acquire_draft_lock(payload: LockAcquireIn, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    rep = db.query(ReportDefinition).filter(ReportDefinition.id == payload.report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    now = datetime.now(timezone.utc)
    existing = db.query(ReportDraftLock).filter(ReportDraftLock.report_id == rep.id).first()
    if existing:
        exp = existing.expires_at if existing.expires_at.tzinfo else existing.expires_at.replace(tzinfo=timezone.utc)
        if exp > now and existing.locked_by_email != current_user.email:
            raise HTTPException(status_code=409, detail=f"Report currently locked for editing by {existing.locked_by_email}.")
        existing.locked_by_email = current_user.email
        existing.base_version = rep.current_version
        existing.expires_at = now + timedelta(minutes=payload.ttl_minutes)
    else:
        db.add(ReportDraftLock(org_id=current_user.org_id, report_id=rep.id, locked_by_email=current_user.email, base_version=rep.current_version, expires_at=now + timedelta(minutes=payload.ttl_minutes)))
    db.add(CollaborationActivity(org_id=current_user.org_id, actor_email=current_user.email, activity_type="lock_acquired", resource_type="report", resource_id=str(rep.id), summary=f"Started editing '{rep.name}' (v{rep.current_version})"))
    db.commit()
    return {"locked": True, "report_id": rep.id, "locked_by": current_user.email, "base_version": rep.current_version}


@router.post("/locks/{report_id}/release")
def release_draft_lock(report_id: int, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    existing = db.query(ReportDraftLock).filter(ReportDraftLock.report_id == report_id, ReportDraftLock.org_id == current_user.org_id).first()
    if existing and (existing.locked_by_email == current_user.email or current_user.role in {"super_admin", "org_admin"}):
        db.delete(existing)
        db.commit()
    return {"released": True}


@router.get("/activity")
def list_activity(current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = db.query(CollaborationActivity).filter(CollaborationActivity.org_id == current_user.org_id).order_by(CollaborationActivity.created_at.desc()).limit(50).all()
    return [{"id": a.id, "actor_email": a.actor_email, "activity_type": a.activity_type, "resource_type": a.resource_type, "resource_id": a.resource_id, "summary": a.summary, "created_at": a.created_at} for a in rows]

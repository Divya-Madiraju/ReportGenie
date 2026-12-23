"""Enterprise Resilience & Recovery API (v8.0).

Reuses v3.0 BackupRecord for real SHA-256 disk integrity verification. Adds
RPO/RTO policy configuration, restore-point readiness checks, DR runbooks, and
simulated recovery drill logs (clearly labeled — NEVER performs destructive
restoration against production data).
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import BackupRecord, RecoveryRunbookDrill, ResilienceConfig, User

router = APIRouter(prefix="/resilience", tags=["Resilience & Recovery"])


class ConfigIn(BaseModel):
    rpo_minutes: int = Field(default=60, ge=5, le=10080)
    rto_minutes: int = Field(default=120, ge=5, le=10080)
    backup_schedule_cron: str = Field(default="0 2 * * *", min_length=5, max_length=64)
    retention_days: int = Field(default=30, ge=1, le=3650)


class DrillIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    backup_id: Optional[int] = None
    runbook_steps: List[str] = ["Locate verified backup", "Verify SHA-256 checksum", "Spin isolated staging DB", "Run smoke health checks"]
    estimated_rto_minutes: int = Field(default=45, ge=1, le=10080)
    notes: str = ""


@router.get("/config")
def get_resilience_config(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    cfg = db.query(ResilienceConfig).filter(ResilienceConfig.org_id == current_user.org_id).first()
    if not cfg:
        return {
            "rpo_minutes": 60,
            "rto_minutes": 120,
            "backup_schedule_cron": "0 2 * * *",
            "retention_days": 30,
            "last_verified_at": None,
            "configured": False,
        }
    return {
        "rpo_minutes": cfg.rpo_minutes,
        "rto_minutes": cfg.rto_minutes,
        "backup_schedule_cron": cfg.backup_schedule_cron,
        "retention_days": cfg.retention_days,
        "last_verified_at": cfg.last_verified_at,
        "updated_by": cfg.updated_by,
        "configured": True,
    }


@router.put("/config")
def update_resilience_config(
    payload: ConfigIn,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    cfg = db.query(ResilienceConfig).filter(ResilienceConfig.org_id == current_user.org_id).first()
    if cfg:
        for k, v in payload.model_dump().items():
            setattr(cfg, k, v)
        cfg.updated_by = current_user.email
    else:
        cfg = ResilienceConfig(org_id=current_user.org_id, updated_by=current_user.email, **payload.model_dump())
        db.add(cfg)
    db.commit()
    record_audit(db, current_user, "resilience.config_updated", "resilience_config", current_user.org_id, payload.model_dump())
    return get_resilience_config(current_user, db)


@router.get("/backups/verify")
def verify_backups(
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    backups = db.query(BackupRecord).filter(BackupRecord.org_id == current_user.org_id).order_by(BackupRecord.id.desc()).all()
    results = []
    verified_cnt = 0
    for b in backups:
        path = Path(b.file_path)
        exists = path.exists()
        checksum_match = False
        if exists:
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            checksum_match = actual == b.checksum_sha256
        if checksum_match:
            verified_cnt += 1
        results.append({
            "id": b.id,
            "backup_name": b.backup_name,
            "size_bytes": b.size_bytes,
            "file_present": exists,
            "checksum_verified": checksum_match,
            "status": "verified" if checksum_match else ("corrupted" if exists else "missing_file"),
            "created_at": b.created_at,
        })

    cfg = db.query(ResilienceConfig).filter(ResilienceConfig.org_id == current_user.org_id).first()
    if cfg:
        cfg.last_verified_at = datetime.now(timezone.utc)
        db.commit()

    return {
        "total_backups": len(backups),
        "verified_backups": verified_cnt,
        "readiness_status": "ready" if verified_cnt > 0 else "no_verified_backup",
        "results": results,
    }


@router.get("/drills")
def list_drills(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(RecoveryRunbookDrill).filter(RecoveryRunbookDrill.org_id == current_user.org_id).order_by(RecoveryRunbookDrill.id.desc()).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "drill_type": r.drill_type,
            "is_simulated": r.is_simulated,
            "backup_id": r.backup_id,
            "status": r.status,
            "estimated_rto_minutes": r.estimated_rto_minutes,
            "runbook_steps": r.runbook_steps_json,
            "notes": r.notes,
            "executed_by": r.executed_by,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/drills", status_code=status.HTTP_201_CREATED)
def run_simulated_recovery_drill(
    payload: DrillIn,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    """Executes a non-destructive simulated recovery readiness check."""
    cfg = db.query(ResilienceConfig).filter(ResilienceConfig.org_id == current_user.org_id).first()
    target_rto = cfg.rto_minutes if cfg else 120
    backup_ok = False
    if payload.backup_id:
        b = db.query(BackupRecord).filter(BackupRecord.id == payload.backup_id, BackupRecord.org_id == current_user.org_id).first()
        if not b:
            raise HTTPException(status_code=404, detail="Backup record not found.")
        p = Path(b.file_path)
        backup_ok = p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == b.checksum_sha256
    else:
        backup_ok = db.query(BackupRecord).filter(BackupRecord.org_id == current_user.org_id).count() > 0

    within_rto = payload.estimated_rto_minutes <= target_rto
    status_val = "passed" if (backup_ok and within_rto) else ("warning" if backup_ok else "failed")

    rec = RecoveryRunbookDrill(
        org_id=current_user.org_id,
        title=payload.title,
        runbook_steps_json=payload.runbook_steps,
        drill_type="simulated_readiness_check",
        is_simulated=True,
        backup_id=payload.backup_id,
        status=status_val,
        estimated_rto_minutes=payload.estimated_rto_minutes,
        notes=payload.notes or "Non-destructive simulated readiness check only; production DB was not modified.",
        executed_by=current_user.email,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    record_audit(db, current_user, "resilience.drill_executed", "recovery_drill", rec.id, {"status": status_val, "simulated": True})
    return {
        "id": rec.id,
        "title": rec.title,
        "is_simulated": True,
        "backup_verified": backup_ok,
        "within_rto": within_rto,
        "status": rec.status,
        "notice": "SIMULATED CHECK — No destructive database restoration was executed.",
    }

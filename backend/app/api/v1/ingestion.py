"""Ingestion jobs, execution history, and failed-record quarantine API."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import DataSource, FailedIngestionRecord, IngestionExecutionLog, IngestionJob, User
from app.services.ingestion_engine import run_ingestion_job

router = APIRouter(prefix="/ingestion", tags=["Data Ingestion"])


class IngestionJobCreate(BaseModel):
    data_source_id: int
    target_dataset_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=200)
    mode: str = "full"
    deduplicate: bool = True
    incremental_key: str = ""
    max_retries: int = 3
    schedule_cron: str = ""


@router.get("/jobs")
def list_jobs(
    current_user: User = Depends(require_permission("ingestion:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(IngestionJob).filter(IngestionJob.org_id == current_user.org_id).order_by(IngestionJob.created_at.desc()).all()
    return [
        {
            "id": j.id,
            "name": j.name,
            "data_source_id": j.data_source_id,
            "target_dataset_id": j.target_dataset_id,
            "mode": j.mode,
            "deduplicate": j.deduplicate,
            "max_retries": j.max_retries,
            "schedule_cron": j.schedule_cron,
            "is_enabled": j.is_enabled,
            "last_status": j.last_status,
            "last_run_at": j.last_run_at,
        }
        for j in rows
    ]


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(
    payload: IngestionJobCreate,
    request: Request,
    current_user: User = Depends(require_permission("ingestion:run")),
    db: Session = Depends(get_db),
):
    src = db.query(DataSource).filter(DataSource.id == payload.data_source_id, DataSource.org_id == current_user.org_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found.")
    job = IngestionJob(org_id=current_user.org_id, **payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    record_audit(db, current_user, "ingestion.job_create", "ingestion_job", job.id, {"name": job.name}, request)
    return {"id": job.id, "name": job.name, "mode": job.mode, "last_status": job.last_status}


@router.post("/jobs/{job_id}/run")
def execute_job(
    job_id: int,
    request: Request,
    current_user: User = Depends(require_permission("ingestion:run")),
    db: Session = Depends(get_db),
):
    job = db.query(IngestionJob).filter(IngestionJob.id == job_id, IngestionJob.org_id == current_user.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Ingestion job not found.")
    log = run_ingestion_job(db, job, user_id=current_user.id)
    record_audit(db, current_user, "ingestion.run", "ingestion_job", job.id, {"status": log.status, "rows_loaded": log.rows_loaded}, request)
    return {
        "execution_id": log.id,
        "status": log.status,
        "rows_read": log.rows_read,
        "rows_loaded": log.rows_loaded,
        "rows_rejected": log.rows_rejected,
        "duplicates_skipped": log.duplicates_skipped,
        "attempts": log.attempts,
        "duration_ms": log.duration_ms,
        "target_dataset_id": job.target_dataset_id,
        "error_message": log.error_message,
    }


@router.get("/logs")
def list_execution_logs(
    limit: int = 50,
    current_user: User = Depends(require_permission("ingestion:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(IngestionExecutionLog)
        .filter(IngestionExecutionLog.org_id == current_user.org_id)
        .order_by(IngestionExecutionLog.created_at.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        {
            "id": l.id,
            "job_id": l.job_id,
            "status": l.status,
            "rows_read": l.rows_read,
            "rows_loaded": l.rows_loaded,
            "rows_rejected": l.rows_rejected,
            "duplicates_skipped": l.duplicates_skipped,
            "attempts": l.attempts,
            "duration_ms": l.duration_ms,
            "error_message": l.error_message,
            "started_at": l.started_at,
            "finished_at": l.finished_at,
        }
        for l in rows
    ]


@router.get("/logs/{execution_id}/failed-records")
def list_failed_records(
    execution_id: int,
    current_user: User = Depends(require_permission("ingestion:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FailedIngestionRecord)
        .filter(FailedIngestionRecord.org_id == current_user.org_id, FailedIngestionRecord.execution_log_id == execution_id)
        .limit(200)
        .all()
    )
    return [{"id": r.id, "raw_record": r.raw_record_json, "reason": r.reason} for r in rows]

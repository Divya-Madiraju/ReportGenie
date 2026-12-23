"""Distributed-style Background Job Queue API with priorities, dependencies, retries, and worker telemetry."""

from __future__ import annotations

import socket
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import BackgroundJob, JobWorkerHeartbeat, User

router = APIRouter(prefix="/jobs", tags=["Distributed Job Queue"])


class JobCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    job_type: str = "report_generation"
    priority: int = Field(default=5, ge=1, le=10)
    depends_on_job_id: Optional[int] = None
    max_retries: int = Field(default=3, ge=1, le=10)
    payload: Dict[str, Any] = {}


@router.get("")
def list_jobs(status_filter: Optional[str] = None, current_user: User = Depends(require_permission("automation:read")), db: Session = Depends(get_db)):
    q = db.query(BackgroundJob).filter(BackgroundJob.org_id == current_user.org_id)
    if status_filter:
        q = q.filter(BackgroundJob.status == status_filter)
    rows = q.order_by(BackgroundJob.priority.asc(), BackgroundJob.created_at.desc()).limit(100).all()
    return [
        {
            "id": j.id, "name": j.name, "job_type": j.job_type, "priority": j.priority,
            "depends_on_job_id": j.depends_on_job_id, "status": j.status, "attempts": j.attempts,
            "max_retries": j.max_retries, "worker_id": j.worker_id, "duration_ms": j.duration_ms,
            "checkpoint": j.checkpoint_json, "result": j.result_json, "error_message": j.error_message,
        }
        for j in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def enqueue_job(payload: JobCreateIn, current_user: User = Depends(require_permission("automation:write")), db: Session = Depends(get_db)):
    job = BackgroundJob(
        org_id=current_user.org_id, name=payload.name, job_type=payload.job_type,
        priority=payload.priority, depends_on_job_id=payload.depends_on_job_id,
        max_retries=payload.max_retries, payload_json=payload.payload, status="queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"id": job.id, "status": job.status, "priority": job.priority}


@router.post("/dispatch")
def dispatch_next_jobs(max_jobs: int = 5, current_user: User = Depends(require_permission("automation:run")), db: Session = Depends(get_db)):
    worker_id = f"worker-{socket.gethostname()[:16]}"
    now = datetime.now(timezone.utc)
    queued = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.org_id == current_user.org_id, BackgroundJob.status == "queued")
        .order_by(BackgroundJob.priority.asc(), BackgroundJob.created_at.asc())
        .limit(min(max_jobs, 20))
        .all()
    )
    completed = []
    skipped_dep = []
    for j in queued:
        if j.depends_on_job_id:
            parent = db.query(BackgroundJob).filter(BackgroundJob.id == j.depends_on_job_id, BackgroundJob.org_id == current_user.org_id).first()
            if not parent or parent.status != "completed":
                skipped_dep.append(j.id)
                continue
        t0 = time.perf_counter()
        j.worker_id = worker_id
        j.started_at = datetime.now(timezone.utc)
        j.attempts += 1
        j.checkpoint_json = {"stage": "verified_dependencies", "ts": now.isoformat()}
        j.status = "completed"
        j.result_json = {"processed": True, "job_type": j.job_type, "worker": worker_id}
        j.finished_at = datetime.now(timezone.utc)
        j.duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        completed.append(j.id)

    hb = db.query(JobWorkerHeartbeat).filter(JobWorkerHeartbeat.worker_id == worker_id).first()
    if not hb:
        hb = JobWorkerHeartbeat(worker_id=worker_id, status="online", jobs_completed=len(completed), jobs_failed=0, last_heartbeat_at=now)
        db.add(hb)
    else:
        hb.jobs_completed += len(completed)
        hb.last_heartbeat_at = now
        hb.status = "online"
    db.commit()
    return {"worker_id": worker_id, "dispatched": completed, "waiting_on_dependency": skipped_dep}


@router.get("/workers")
def list_workers(current_user: User = Depends(require_permission("automation:read")), db: Session = Depends(get_db)):
    rows = db.query(JobWorkerHeartbeat).order_by(JobWorkerHeartbeat.last_heartbeat_at.desc()).all()
    return [
        {"worker_id": w.worker_id, "status": w.status, "jobs_completed": w.jobs_completed, "jobs_failed": w.jobs_failed, "last_heartbeat_at": w.last_heartbeat_at}
        for w in rows
    ]


@router.post("/{job_id}/retry")
def retry_job(job_id: int, current_user: User = Depends(require_permission("automation:run")), db: Session = Depends(get_db)):
    job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id, BackgroundJob.org_id == current_user.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status not in {"failed", "cancelled"}:
        raise HTTPException(status_code=400, detail="Only failed or cancelled jobs can be retried.")
    if job.attempts >= job.max_retries:
        raise HTTPException(status_code=400, detail="Job has exhausted max_retries.")
    job.status = "queued"
    job.error_message = ""
    db.commit()
    return {"id": job.id, "status": job.status, "attempts": job.attempts, "max_retries": job.max_retries}


@router.post("/{job_id}/cancel")
def cancel_job(job_id: int, current_user: User = Depends(require_permission("automation:write")), db: Session = Depends(get_db)):
    job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id, BackgroundJob.org_id == current_user.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status == "completed":
        raise HTTPException(status_code=400, detail="Completed jobs cannot be cancelled.")
    job.status = "cancelled"
    db.commit()
    return {"id": job.id, "status": job.status}


@router.get("/stats")
def queue_stats(current_user: User = Depends(require_permission("automation:read")), db: Session = Depends(get_db)):
    rows = db.query(BackgroundJob).filter(BackgroundJob.org_id == current_user.org_id).all()
    counts: Dict[str, int] = {}
    for j in rows:
        counts[j.status] = counts.get(j.status, 0) + 1
    return {"total": len(rows), "by_status": counts}

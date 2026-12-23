"""Enterprise Monitoring, API Performance & Resource Health API."""

from __future__ import annotations

import os
import platform

import psutil
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.metrics import metrics_collector
from app.db.session import get_db
from app.models import IngestionExecutionLog, PipelineRun, ReportExecutionLog, User

router = APIRouter(prefix="/monitoring", tags=["Monitoring & Performance"])


@router.get("/overview")
def monitoring_overview(current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    proc = psutil.Process(os.getpid())
    mem = proc.memory_info()
    api_stats = metrics_collector.snapshot()
    rep_logs = db.query(ReportExecutionLog).filter(ReportExecutionLog.org_id == current_user.org_id).order_by(ReportExecutionLog.created_at.desc()).limit(50).all()
    avg_rep_ms = round(sum(r.duration_ms for r in rep_logs) / len(rep_logs), 1) if rep_logs else 0.0
    dag_runs = db.query(PipelineRun).filter(PipelineRun.org_id == current_user.org_id).order_by(PipelineRun.created_at.desc()).limit(50).all()
    ing_logs = db.query(IngestionExecutionLog).filter(IngestionExecutionLog.org_id == current_user.org_id).order_by(IngestionExecutionLog.created_at.desc()).limit(50).all()

    return {
        "api": api_stats,
        "system": {
            "python_version": platform.python_version(),
            "platform": platform.system(),
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_rss_mb": round(mem.rss / (1024 * 1024), 1),
            "system_memory_pct": psutil.virtual_memory().percent,
        },
        "jobs": {
            "recent_report_executions": len(rep_logs),
            "avg_report_duration_ms": avg_rep_ms,
            "recent_pipeline_runs": len(dag_runs),
            "pipeline_failures": sum(1 for r in dag_runs if r.status == "failed"),
            "recent_ingestion_runs": len(ing_logs),
            "ingestion_failures": sum(1 for l in ing_logs if l.status == "failed"),
        },
    }

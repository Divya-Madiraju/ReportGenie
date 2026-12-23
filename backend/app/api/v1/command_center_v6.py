"""Unified Enterprise Command Center API (v6.0): role-aware operational overview."""

from __future__ import annotations

import psutil
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.metrics import metrics_collector
from app.db.session import get_db
from app.models import (
    AIAgentRun,
    AnomalyAlertEvent,
    Dataset,
    IncidentRecord,
    IngestedDocument,
    LakehouseLayerTable,
    ModelRegistryEntry,
    PipelineRun,
    ReportDefinition,
    StreamChannel,
    User,
)

router = APIRouter(prefix="/command-center", tags=["Enterprise Command Center"])


@router.get("/overview")
def command_center_overview(current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    oid = current_user.org_id
    open_inc = db.query(IncidentRecord).filter(IncidentRecord.org_id == oid, IncidentRecord.status != "resolved").count()
    crit_inc = db.query(IncidentRecord).filter(IncidentRecord.org_id == oid, IncidentRecord.severity == "critical", IncidentRecord.status != "resolved").count()
    datasets = db.query(Dataset).filter(Dataset.org_id == oid).all()
    avg_q = round(sum(d.quality_score for d in datasets) / len(datasets), 1) if datasets else 100.0
    api = metrics_collector.snapshot()
    return {
        "role_view": current_user.role,
        "data_platform": {
            "datasets": len(datasets),
            "avg_quality_score": avg_q,
            "lakehouse_tables": db.query(LakehouseLayerTable).filter(LakehouseLayerTable.org_id == oid).count(),
            "stream_channels": db.query(StreamChannel).filter(StreamChannel.org_id == oid).count(),
            "pipeline_runs": db.query(PipelineRun).filter(PipelineRun.org_id == oid).count(),
        },
        "intelligence": {
            "reports": db.query(ReportDefinition).filter(ReportDefinition.org_id == oid).count(),
            "ai_agent_runs": db.query(AIAgentRun).filter(AIAgentRun.org_id == oid).count(),
            "registered_models": db.query(ModelRegistryEntry).filter(ModelRegistryEntry.org_id == oid).count(),
            "ingested_documents": db.query(IngestedDocument).filter(IngestedDocument.org_id == oid).count(),
        },
        "governance_and_ops": {
            "open_incidents": open_inc,
            "critical_incidents": crit_inc,
            "anomaly_alerts": db.query(AnomalyAlertEvent).filter(AnomalyAlertEvent.org_id == oid).count(),
            "api_error_rate_pct": api["error_rate_pct"],
            "api_p95_ms": api["latency_ms"]["p95"],
            "memory_pct": psutil.virtual_memory().percent,
        },
    }

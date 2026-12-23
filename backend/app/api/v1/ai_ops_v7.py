"""Unified AI Operations Center API (v7.0).

Role-aware operational dashboard aggregating AI research agents, knowledge index
health, model registry, workflow execution, zero-trust security events, pipelines,
and host health.
"""

from __future__ import annotations

import psutil
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.metrics import metrics_collector
from app.db.session import get_db
from app.models import (
    AIAgentRun,
    AIWorkflowBlueprint,
    IncidentRecord,
    KnowledgeDocument,
    KnowledgeEntity,
    ModelRegistryEntry,
    PipelineRun,
    ResearchAgentRun,
    SimulationRun,
    User,
    ZeroTrustSessionRisk,
)

router = APIRouter(prefix="/ai-ops", tags=["AI Operations Center"])


@router.get("/overview")
def ai_ops_overview(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    oid = current_user.org_id
    research_runs = db.query(ResearchAgentRun).filter(ResearchAgentRun.org_id == oid).all()
    agent_runs = db.query(AIAgentRun).filter(AIAgentRun.org_id == oid).count()
    kb_docs = db.query(KnowledgeDocument).filter(KnowledgeDocument.org_id == oid).count()
    kb_entities = db.query(KnowledgeEntity).filter(KnowledgeEntity.org_id == oid).count()
    models = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.org_id == oid).all()
    workflows = db.query(AIWorkflowBlueprint).filter(AIWorkflowBlueprint.org_id == oid).all()
    sims = db.query(SimulationRun).filter(SimulationRun.org_id == oid).count()
    zt_events = db.query(ZeroTrustSessionRisk).filter(ZeroTrustSessionRisk.org_id == oid).all()
    open_incidents = (
        db.query(IncidentRecord)
        .filter(IncidentRecord.org_id == oid, IncidentRecord.status.in_(["open", "investigating"]))
        .count()
    )
    pipeline_runs = db.query(PipelineRun).filter(PipelineRun.org_id == oid).count()

    snap = metrics_collector.snapshot()
    p95 = round(float(snap.get("latency_ms", {}).get("p95", 0.0)), 2)

    role_view = (
        "security_admin" if current_user.role in ("super_admin", "org_admin")
        else "ai_operator" if current_user.role in ("data_analyst", "reporting_manager")
        else "viewer"
    )
    return {
        "role_view": role_view,
        "agents": {
            "research_runs_total": len(research_runs),
            "research_awaiting_approval": sum(1 for r in research_runs if r.status == "awaiting_approval"),
            "research_completed": sum(1 for r in research_runs if r.status in ("completed", "recovered")),
            "v5_agent_runs": agent_runs,
        },
        "knowledge_and_rag": {
            "indexed_documents": kb_docs,
            "extracted_entities": kb_entities,
        },
        "models_and_simulation": {
            "registered_models": len(models),
            "production_models": sum(1 for m in models if m.stage == "production"),
            "drift_alerts": sum(1 for m in models if m.drift_status != "healthy"),
            "simulation_runs": sims,
        },
        "automation": {
            "workflow_blueprints": len(workflows),
            "active_workflows": sum(1 for w in workflows if w.status == "active"),
            "total_workflow_executions": sum(w.run_count for w in workflows),
            "pipeline_runs": pipeline_runs,
        },
        "security_and_health": {
            "policy_evaluations": len(zt_events),
            "denied_or_challenged": sum(1 for e in zt_events if e.decision != "allow"),
            "open_incidents": open_incidents,
            "api_p95_ms": p95,
            "memory_pct": round(psutil.virtual_memory().percent, 1),
        },
    }

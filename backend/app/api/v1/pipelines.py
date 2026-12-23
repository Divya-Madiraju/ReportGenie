"""Advanced ETL & DAG Pipeline Orchestration API."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import PipelineDAG, PipelineEdge, PipelineNode, PipelineNodeRun, PipelineRun, User
from app.services.pipeline_dag import build_execution_layers, run_dag

router = APIRouter(prefix="/pipelines", tags=["Pipeline Orchestration (DAG)"])


class DAGNodeIn(BaseModel):
    node_key: str
    label: str
    node_type: str = "transform"
    config: Dict[str, Any] = {}
    max_retries: int = 2
    pos_x: int = 0
    pos_y: int = 0


class DAGEdgeIn(BaseModel):
    source_key: str
    target_key: str
    condition_expr: str = "always"


class DAGCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    max_parallelism: int = 4
    schedule_cron: str = ""
    nodes: List[DAGNodeIn] = []
    edges: List[DAGEdgeIn] = []


@router.get("/dags")
def list_dags(current_user: User = Depends(require_permission("etl:read")), db: Session = Depends(get_db)):
    rows = db.query(PipelineDAG).filter(PipelineDAG.org_id == current_user.org_id).order_by(PipelineDAG.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "description": d.description,
            "version": d.version,
            "max_parallelism": d.max_parallelism,
            "last_status": d.last_status,
            "last_run_at": d.last_run_at,
            "nodes": [{"node_key": n.node_key, "label": n.label, "node_type": n.node_type, "config": n.config_json, "pos_x": n.pos_x, "pos_y": n.pos_y} for n in d.nodes],
            "edges": [{"source_key": e.source_key, "target_key": e.target_key, "condition_expr": e.condition_expr} for e in d.edges],
        }
        for d in rows
    ]


@router.post("/dags", status_code=status.HTTP_201_CREATED)
def create_dag(payload: DAGCreate, current_user: User = Depends(require_permission("etl:write")), db: Session = Depends(get_db)):
    try:
        build_execution_layers([n.node_key for n in payload.nodes], [(e.source_key, e.target_key) for e in payload.edges])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    dag = PipelineDAG(org_id=current_user.org_id, name=payload.name, description=payload.description, max_parallelism=payload.max_parallelism, schedule_cron=payload.schedule_cron)
    db.add(dag)
    db.flush()
    for n in payload.nodes:
        db.add(PipelineNode(dag_id=dag.id, node_key=n.node_key, label=n.label, node_type=n.node_type, config_json=n.config, max_retries=n.max_retries, pos_x=n.pos_x, pos_y=n.pos_y))
    for e in payload.edges:
        db.add(PipelineEdge(dag_id=dag.id, source_key=e.source_key, target_key=e.target_key, condition_expr=e.condition_expr))
    db.commit()
    db.refresh(dag)
    return {"id": dag.id, "name": dag.name, "version": dag.version, "node_count": len(payload.nodes)}


@router.post("/dags/{dag_id}/run")
def execute_dag(dag_id: int, current_user: User = Depends(require_permission("etl:run")), db: Session = Depends(get_db)):
    dag = db.query(PipelineDAG).filter(PipelineDAG.id == dag_id, PipelineDAG.org_id == current_user.org_id).first()
    if not dag:
        raise HTTPException(status_code=404, detail="Pipeline DAG not found.")
    try:
        return run_dag(db, dag)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/runs")
def list_runs(current_user: User = Depends(require_permission("etl:read")), db: Session = Depends(get_db)):
    rows = db.query(PipelineRun).filter(PipelineRun.org_id == current_user.org_id).order_by(PipelineRun.created_at.desc()).limit(50).all()
    out = []
    for r in rows:
        nruns = db.query(PipelineNodeRun).filter(PipelineNodeRun.run_id == r.id).all()
        out.append({
            "id": r.id, "dag_id": r.dag_id, "dag_version": r.dag_version, "status": r.status,
            "checkpoint_node": r.checkpoint_node, "duration_ms": r.duration_ms, "metrics": r.metrics_json,
            "node_runs": [{"node_key": nr.node_key, "status": nr.status, "attempts": nr.attempts, "rows_processed": nr.rows_processed, "duration_ms": nr.duration_ms, "summary": nr.output_summary} for nr in nruns],
        })
    return out

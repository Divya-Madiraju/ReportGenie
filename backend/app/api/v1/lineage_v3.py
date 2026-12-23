"""Advanced Data Lineage impact analysis and snapshot history API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, LineageEdge, LineageSnapshot, ReportDefinition, User
from app.services.lineage_engine import trace_lineage

router = APIRouter(prefix="/lineage-v3", tags=["Advanced Lineage & Impact"])


class SnapshotIn(BaseModel):
    label: str


def _collect_all_edges(db: Session, org_id: int):
    edges = []
    for e in db.query(LineageEdge).filter(LineageEdge.org_id == org_id).all():
        edges.append({"upstream": f"{e.upstream_type}:{e.upstream_id}", "downstream": f"{e.downstream_type}:{e.downstream_id}", "transformation": e.transformation})
    for ds in db.query(Dataset).filter(Dataset.org_id == org_id).all():
        if ds.data_source_id:
            edges.append({"upstream": f"datasource:{ds.data_source_id}", "downstream": f"dataset:{ds.name}", "transformation": "ingestion"})
    for r in db.query(ReportDefinition).filter(ReportDefinition.org_id == org_id).all():
        ds = db.get(Dataset, r.dataset_id)
        if ds:
            edges.append({"upstream": f"dataset:{ds.name}", "downstream": f"report:{r.name}", "transformation": r.report_type})
    return edges


@router.get("/impact")
def impact_analysis(node: str, current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    edges = _collect_all_edges(db, current_user.org_id)
    return trace_lineage(edges, node)


@router.get("/graph")
def full_lineage_graph(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    edges = _collect_all_edges(db, current_user.org_id)
    node_set = sorted({e["upstream"] for e in edges} | {e["downstream"] for e in edges})
    return {"nodes": node_set, "edges": edges}


@router.get("/snapshots")
def list_snapshots(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(LineageSnapshot).filter(LineageSnapshot.org_id == current_user.org_id).order_by(LineageSnapshot.created_at.desc()).all()
    return [{"id": s.id, "label": s.label, "node_count": s.node_count, "edge_count": s.edge_count, "created_at": s.created_at} for s in rows]


@router.post("/snapshots", status_code=status.HTTP_201_CREATED)
def capture_snapshot(payload: SnapshotIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    edges = _collect_all_edges(db, current_user.org_id)
    nodes = sorted({e["upstream"] for e in edges} | {e["downstream"] for e in edges})
    snap = LineageSnapshot(org_id=current_user.org_id, label=payload.label, node_count=len(nodes), edge_count=len(edges), graph_json={"nodes": nodes, "edges": edges})
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return {"id": snap.id, "label": snap.label, "node_count": snap.node_count, "edge_count": snap.edge_count}

"""Graph Analytics Engine API (v6.0): centrality, communities, shortest paths over lineage & data graphs."""

from __future__ import annotations

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.api.v1.lineage_v3 import _collect_all_edges
from app.db.session import get_db
from app.models import User

router = APIRouter(prefix="/graph", tags=["Graph Analytics Engine"])


def _build_nx_graph(edges: list[dict]) -> nx.DiGraph:
    g = nx.DiGraph()
    for e in edges:
        g.add_edge(e["upstream"], e["downstream"], label=e.get("transformation", ""))
    return g


@router.get("/analyze")
def analyze_graph(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    edges = _collect_all_edges(db, current_user.org_id)
    g = _build_nx_graph(edges)
    if g.number_of_nodes() == 0:
        return {"node_count": 0, "edge_count": 0, "centrality": [], "communities": []}

    deg = nx.degree_centrality(g)
    undir = g.to_undirected()
    comps = [sorted(list(c)) for c in nx.connected_components(undir)]
    ranking = sorted(
        [{"node": n, "degree_centrality": round(score, 4), "in_degree": g.in_degree(n), "out_degree": g.out_degree(n)} for n, score in deg.items()],
        key=lambda x: x["degree_centrality"],
        reverse=True,
    )
    return {
        "node_count": g.number_of_nodes(),
        "edge_count": g.number_of_edges(),
        "community_count": len(comps),
        "centrality": ranking[:30],
        "communities": comps[:15],
    }


@router.get("/shortest-path")
def shortest_path(source: str = Query(...), target: str = Query(...), current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    g = _build_nx_graph(_collect_all_edges(db, current_user.org_id))
    if source not in g or target not in g:
        raise HTTPException(status_code=404, detail="Source or target node not found in graph.")
    try:
        path = nx.shortest_path(g.to_undirected(), source=source, target=target)
    except nx.NetworkXNoPath as exc:
        raise HTTPException(status_code=404, detail="No path connects the selected nodes.") from exc
    return {"source": source, "target": target, "hops": len(path) - 1, "path": path}

"""Advanced Data Lineage traversal and blast-radius impact analysis engine (BFS)."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any, Dict, List, Set, Tuple


def trace_lineage(edges: List[Dict[str, str]], root_node: str) -> Dict[str, Any]:
    fwd: Dict[str, List[str]] = defaultdict(list)
    rev: Dict[str, List[str]] = defaultdict(list)
    nodes: Set[str] = {root_node}
    for e in edges:
        u, v = e["upstream"], e["downstream"]
        fwd[u].append(v)
        rev[v].append(u)
        nodes.add(u)
        nodes.add(v)

    def bfs(adj: Dict[str, List[str]]) -> List[str]:
        seen = {root_node}
        q = deque([root_node])
        found: List[str] = []
        while q:
            cur = q.popleft()
            for nxt in sorted(adj.get(cur, [])):
                if nxt not in seen:
                    seen.add(nxt)
                    found.append(nxt)
                    q.append(nxt)
        return found

    upstream = bfs(rev)
    downstream = bfs(fwd)
    impact_score = min(100, len(downstream) * 20)
    return {
        "root": root_node,
        "upstream": upstream,
        "downstream": downstream,
        "upstream_count": len(upstream),
        "downstream_impact_count": len(downstream),
        "blast_radius_score": impact_score,
        "severity": "high" if impact_score >= 60 else "medium" if impact_score >= 20 else "low",
    }

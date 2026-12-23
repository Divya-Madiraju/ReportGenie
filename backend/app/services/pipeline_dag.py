"""DAG Pipeline Orchestrator supporting topological validation, cycle detection,
parallel layer execution, checkpoints, retries, and conditional execution.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from app.models import Dataset, PipelineDAG, PipelineNodeRun, PipelineRun
from app.services.etl_engine import execute_pipeline
from app.services.ingestion_engine import load_dataset_records
from app.services.quality_engine import compute_dataset_profile


def build_execution_layers(node_keys: List[str], edges: List[Tuple[str, str]]) -> List[List[str]]:
    """Compute topologically ordered parallel execution layers; raises ValueError on cycles."""
    indeg: Dict[str, int] = {k: 0 for k in node_keys}
    adj: Dict[str, List[str]] = defaultdict(list)
    for src, dst in edges:
        if src in indeg and dst in indeg:
            adj[src].append(dst)
            indeg[dst] += 1

    queue = deque(sorted(k for k, d in indeg.items() if d == 0))
    layers: List[List[str]] = []
    visited = 0

    while queue:
        layer = list(queue)
        queue.clear()
        layers.append(layer)
        for u in layer:
            visited += 1
            for v in sorted(adj[u]):
                indeg[v] -= 1
                if indeg[v] == 0:
                    queue.append(v)

    if visited != len(node_keys):
        raise ValueError("Cycle detected in pipeline DAG. Pipelines must be acyclic.")
    return layers


def _execute_node_logic(node_type: str, label: str, cfg: Dict[str, Any], records_ctx: List[Dict[str, Any]]) -> Tuple[str, int, str]:
    if node_type == "source":
        return "completed", len(records_ctx), f"Loaded {len(records_ctx)} rows into stream."
    if node_type == "transform":
        steps = cfg.get("steps", [])
        if records_ctx and steps:
            res = execute_pipeline(records_ctx, steps)
            return "completed", res["output_rows"], f"Transformed {res['input_rows']} -> {res['output_rows']} rows."
        return "completed", len(records_ctx), f"Transform '{label}' passed through {len(records_ctx)} rows."
    if node_type == "quality":
        prof = compute_dataset_profile(records_ctx)
        min_score = float(cfg.get("min_score", 0.0))
        if prof["overall_score"] < min_score:
            raise RuntimeError(f"Quality score {prof['overall_score']}% below gate {min_score}%.")
        return "completed", len(records_ctx), f"Quality gate passed ({prof['overall_score']}%)."
    if node_type == "condition":
        threshold = int(cfg.get("min_rows", 0))
        ok = len(records_ctx) >= threshold
        return ("completed" if ok else "skipped"), len(records_ctx), f"Condition rows>={threshold} evaluated to {ok}."
    return "completed", len(records_ctx), f"Executed {node_type} node '{label}'."


def run_dag(db: Session, dag: PipelineDAG) -> Dict[str, Any]:
    node_map = {n.node_key: n for n in dag.nodes}
    edges = [(e.source_key, e.target_key) for e in dag.edges]
    layers = build_execution_layers(list(node_map.keys()), edges)

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    run = PipelineRun(org_id=dag.org_id, dag_id=dag.id, dag_version=dag.version, status="running", started_at=started)
    db.add(run)
    db.flush()

    # Load optional shared dataset context from first source node with dataset_id
    ctx_rows: List[Dict[str, Any]] = []
    for n in dag.nodes:
        ds_id = (n.config_json or {}).get("dataset_id")
        if ds_id:
            ds = db.query(Dataset).filter(Dataset.id == int(ds_id), Dataset.org_id == dag.org_id).first()
            if ds:
                ctx_rows = load_dataset_records(db, ds)
                break

    overall_status = "completed"
    last_checkpoint = ""
    node_results: List[Dict[str, Any]] = []
    workers = max(1, min(8, dag.max_parallelism or 4))

    for layer in layers:
        def _run_one(nk: str):
            node = node_map[nk]
            nt0 = time.perf_counter()
            attempts = 0
            err = ""
            st, rcnt, summ = "failed", 0, ""
            while attempts < max(1, node.max_retries):
                attempts += 1
                try:
                    st, rcnt, summ = _execute_node_logic(node.node_type, node.label, node.config_json or {}, ctx_rows)
                    err = ""
                    break
                except Exception as exc:
                    err = str(exc)
            dur = int((time.perf_counter() - nt0) * 1000)
            return nk, (st if not err else "failed"), attempts, rcnt, dur, (err or summ)

        with ThreadPoolExecutor(max_workers=min(workers, len(layer))) as pool:
            batch = list(pool.map(_run_one, layer))

        layer_failed = False
        for nk, st, att, rcnt, dur, msg in batch:
            db.add(PipelineNodeRun(run_id=run.id, node_key=nk, status=st, attempts=att, rows_processed=rcnt, duration_ms=dur, output_summary=msg))
            node_results.append({"node_key": nk, "status": st, "attempts": att, "rows_processed": rcnt, "duration_ms": dur, "summary": msg})
            if st == "failed":
                layer_failed = True
            else:
                last_checkpoint = nk
        if layer_failed:
            overall_status = "failed"
            break

    total_ms = int((time.perf_counter() - t0) * 1000)
    run.status = overall_status
    run.checkpoint_node = last_checkpoint
    run.duration_ms = total_ms
    run.finished_at = datetime.now(timezone.utc)
    run.metrics_json = {"layers": len(layers), "nodes_executed": len(node_results), "parallel_workers": workers}
    dag.last_status = overall_status
    dag.last_run_at = run.finished_at
    db.commit()
    return {"run_id": run.id, "dag_id": dag.id, "status": overall_status, "layers": layers, "checkpoint_node": last_checkpoint, "duration_ms": total_ms, "node_results": node_results}

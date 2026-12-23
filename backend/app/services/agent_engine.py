"""Autonomous AI Analytics Agent orchestration engine (v5.0).

Executes bounded, permission-checked multi-step analytical workflows using a
deterministic tool registry with zero external paid API keys required.
Consequential actions pause in 'awaiting_approval' until a human approves.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List

from app.core.security import has_permission
from app.services.ai_engine import detect_anomalies, extract_business_insights, generate_executive_summary
from app.services.ai_v2_engine import recommend_charts
from app.services.quality_engine import compute_dataset_profile

ToolFn = Callable[[str, List[Dict[str, Any]]], Dict[str, Any]]

TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    "profile_quality": {
        "permission": "quality:read",
        "description": "Compute 5-dimension data quality profile on dataset records.",
        "fn": lambda _name, rows: compute_dataset_profile(rows),
    },
    "executive_summary": {
        "permission": "analytics:read",
        "description": "Generate statistical summary and key findings.",
        "fn": lambda name, rows: generate_executive_summary(name, rows),
    },
    "extract_insights": {
        "permission": "analytics:read",
        "description": "Detect significant growth/decline, volatility, correlations, and concentration.",
        "fn": lambda _name, rows: {"insights": extract_business_insights(rows)},
    },
    "recommend_charts": {
        "permission": "dashboards:read",
        "description": "Recommend optimal visualizations based on detected schema.",
        "fn": lambda _name, rows: {"charts": recommend_charts(rows)},
    },
    "scan_anomalies": {
        "permission": "analytics:run",
        "description": "Scan primary numeric metric for statistical outliers.",
        "fn": lambda _name, rows: _scan_first_numeric(rows),
    },
}


def _scan_first_numeric(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {"metric": "", "anomalies": []}
    for k, v in rows[0].items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            try:
                return {"metric": k, "anomalies": detect_anomalies(rows, k, "zscore")}
            except Exception:
                continue
    return {"metric": "", "anomalies": []}


def _plan_steps(agent_type: str) -> List[str]:
    if agent_type == "report_builder":
        return ["profile_quality", "executive_summary", "extract_insights", "recommend_charts"]
    if agent_type == "dashboard_advisor":
        return ["profile_quality", "recommend_charts", "extract_insights"]
    return ["profile_quality", "executive_summary", "extract_insights", "scan_anomalies"]


def run_agent_workflow(
    agent_type: str,
    dataset_name: str,
    records: List[Dict[str, Any]],
    user_role: str,
    max_steps: int = 6,
    requires_approval: bool = False,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    planned = _plan_steps(agent_type)[: max(1, min(max_steps, 10))]
    trace: List[Dict[str, Any]] = []
    outputs: Dict[str, Any] = {}

    for idx, tool_name in enumerate(planned, start=1):
        spec = TOOL_REGISTRY[tool_name]
        req_perm = spec["permission"]
        if not has_permission(user_role, req_perm):
            trace.append({"step": idx, "tool": tool_name, "status": "denied", "reason": f"Missing permission '{req_perm}'"})
            continue
        st0 = time.perf_counter()
        result = spec["fn"](dataset_name, records)
        outputs[tool_name] = result
        trace.append({
            "step": idx,
            "tool": tool_name,
            "status": "completed",
            "duration_ms": int((time.perf_counter() - st0) * 1000),
        })

    status = "awaiting_approval" if requires_approval else "completed"
    return {
        "status": status,
        "steps_trace": trace,
        "output": outputs,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }

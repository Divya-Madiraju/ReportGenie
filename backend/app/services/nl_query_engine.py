"""Safe deterministic Natural-Language Report Query compiler.

Converts business questions into validated, parameterized report definitions
without ever executing arbitrary LLM- or user-generated SQL.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.core.exceptions import SafeQueryViolationError
from app.services.ai_engine import detect_anomalies, extract_business_insights
from app.services.report_engine import execute_report_config

FORBIDDEN_PATTERNS = [
    r"\bdrop\s+table\b",
    r"\bdelete\s+from\b",
    r"\btruncate\b",
    r"\balter\s+table\b",
    r"\binsert\s+into\b",
    r"\bupdate\s+\w+\s+set\b",
    r";\s*--",
    r"\bunion\s+select\b",
    r"\bexec\s*\(",
]


def _check_safety(query: str) -> None:
    low = query.lower()
    for pat in FORBIDDEN_PATTERNS:
        if re.search(pat, low):
            raise SafeQueryViolationError("Query rejected by ReportGenie SQL safety guardrails.")


def compile_and_execute_nl_query(query: str, dataset_name: str, records: List[Dict[str, Any]], columns: List[str]) -> Dict[str, Any]:
    _check_safety(query)
    low = query.lower()

    if not records:
        return {"query": query, "intent": "empty", "explanation": "Dataset contains no records.", "columns": [], "rows": [], "kpis": [], "chart_data": []}

    # Identify matched columns
    matched_cols = [c for c in columns if c.lower() in low or c.lower().replace("_", " ") in low]
    num_cols = [c for c in columns if _is_num(records, c)]
    cat_cols = [c for c in columns if c not in num_cols]

    # Pick metric & dimension
    metric = next((c for c in matched_cols if c in num_cols), num_cols[0] if num_cols else (columns[0] if columns else ""))
    dimension = next((c for c in matched_cols if c in cat_cols), cat_cols[0] if cat_cols else "")

    if "anomal" in low or "unusual" in low or "outlier" in low:
        anoms = detect_anomalies(records, metric, "isolation_forest")
        return {
            "query": query,
            "intent": "anomaly_detection",
            "validated_config": {"metric": metric, "method": "isolation_forest"},
            "explanation": f"Scanned '{dataset_name}' for unusual '{metric}' values using Isolation Forest; detected {len(anoms)} anomalies.",
            "anomalies": anoms,
            "columns": ["record_index", "observed_value", "expected_value", "severity", "explanation"],
            "rows": [{k: a[k] for k in ["record_index", "observed_value", "expected_value", "severity", "explanation"]} for a in anoms],
            "kpis": [{"label": "Anomalies Found", "value": str(len(anoms))}, {"label": "Metric Scanned", "value": metric}],
            "chart_data": [],
        }

    if "insight" in low or "risk" in low or "summary" in low or "summarize" in low:
        insights = extract_business_insights(records)
        res = execute_report_config(records, {"group_by": [dimension] if dimension else [], "aggregations": {metric: "sum"} if metric else {}, "sort_by": metric, "sort_asc": False})
        return {
            "query": query,
            "intent": "insight_summary",
            "validated_config": {"group_by": [dimension] if dimension else [], "metric": metric},
            "explanation": f"Generated executive summary & {len(insights)} automated insights on '{dataset_name}'.",
            "insights": insights,
            **res,
        }

    # Determine aggregation intent
    agg = "sum"
    if any(w in low for w in ["average", "avg", "mean"]):
        agg = "mean"
    elif any(w in low for w in ["count", "how many", "number of"]):
        agg = "count"
    elif "max" in low or "highest" in low:
        agg = "max"
    elif "min" in low or "lowest" in low:
        agg = "min"

    top_match = re.search(r"top\s+(\d+)", low)
    limit = int(top_match.group(1)) if top_match else 15
    sort_asc = any(w in low for w in ["bottom", "lowest", "worst"])

    cfg: Dict[str, Any] = {
        "group_by": [dimension] if dimension and any(w in low for w in ["by ", "top", "compare", "department", "category", "region", "product", "channel", "branch", "each", "per "]) else [],
        "aggregations": {metric: agg} if metric else {},
        "sort_by": metric,
        "sort_asc": sort_asc,
        "limit": limit,
        "chart": {"x_axis": dimension or metric, "y_axis": metric},
    }
    res = execute_report_config(records, cfg)
    intent_label = f"{agg.upper()}({metric})" + (f" grouped by {dimension}" if cfg["group_by"] else "")
    return {
        "query": query,
        "intent": "structured_report",
        "validated_config": cfg,
        "explanation": f"Compiled natural-language request into safe parameterized query: {intent_label} on '{dataset_name}' (limit {limit}).",
        **res,
    }


def _is_num(records: List[Dict[str, Any]], col: str) -> bool:
    vals = [r.get(col) for r in records[:40] if r.get(col) not in (None, "")]
    if not vals:
        return False
    ok = 0
    for v in vals:
        try:
            float(v)
            ok += 1
        except (ValueError, TypeError):
            pass
    return ok / len(vals) >= 0.8

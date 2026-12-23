"""Cross-Dataset Visual Join Engine (inner, left, right, full) with schema checks and query planning."""

from __future__ import annotations

import time
from typing import Any, Dict, List

import numpy as np
import pandas as pd


def execute_visual_join(
    base_name: str,
    base_records: List[Dict[str, Any]],
    joins: List[Dict[str, Any]],
    limit: int = 100,
) -> Dict[str, Any]:
    """Execute sequential multi-dataset joins with validation, query plan, and timing telemetry."""
    t0 = time.perf_counter()
    if not base_records:
        return {"columns": [], "rows": [], "total_rows": 0, "plan": [], "duration_ms": 0}

    df = pd.DataFrame(base_records)
    plan: List[Dict[str, Any]] = [{"step": 0, "action": "scan", "dataset": base_name, "rows": len(df)}]

    for idx, spec in enumerate(joins, start=1):
        right_name = spec.get("right_name", f"dataset_{idx}")
        right_rows = spec.get("right_records", [])
        how = str(spec.get("join_type", "inner")).lower()
        if how == "full":
            how = "outer"
        if how not in {"inner", "left", "right", "outer"}:
            raise ValueError(f"Unsupported join type '{spec.get('join_type')}'.")
        left_key = spec.get("left_key", "")
        right_key = spec.get("right_key", left_key)

        rdf = pd.DataFrame(right_rows)
        if left_key not in df.columns:
            raise ValueError(f"Left join key '{left_key}' not found in current result columns.")
        if right_key not in rdf.columns:
            raise ValueError(f"Right join key '{right_key}' not found in '{right_name}'.")

        before = len(df)
        df = df.copy()
        rdf = rdf.copy()
        df[left_key] = df[left_key].astype(str)
        rdf[right_key] = rdf[right_key].astype(str)
        df = df.merge(rdf, how=how, left_on=left_key, right_on=right_key, suffixes=("", f"_{right_name.replace(' ', '_')}"))
        plan.append({
            "step": idx,
            "action": f"{how}_join",
            "right_dataset": right_name,
            "on": f"{left_key} = {right_key}",
            "rows_before": before,
            "right_rows": len(rdf),
            "rows_after": len(df),
            "hint": "broadcast_right" if len(rdf) < 500 else "hash_join",
        })

    clean = df.replace({np.nan: None})
    dur_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "columns": list(clean.columns),
        "rows": clean.head(limit).to_dict(orient="records"),
        "total_rows": len(clean),
        "plan": plan,
        "duration_ms": dur_ms,
    }

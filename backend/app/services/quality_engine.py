"""Data quality profiling and configurable rule evaluation engine."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List

import numpy as np
import pandas as pd


def compute_dataset_profile(records: List[Dict[str, Any]], last_refreshed_at: datetime | None = None) -> Dict[str, Any]:
    if not records:
        return {
            "overall_score": 0.0,
            "dimensions": {
                "completeness": 0.0,
                "uniqueness": 0.0,
                "validity": 0.0,
                "consistency": 0.0,
                "freshness": 0.0,
            },
            "row_count": 0,
            "column_count": 0,
            "duplicate_rows": 0,
            "columns": [],
        }

    df = pd.DataFrame(records)
    total_cells = max(1, df.shape[0] * df.shape[1])
    non_null_cells = int(df.replace("", np.nan).notna().sum().sum())
    completeness = round((non_null_cells / total_cells) * 100, 2)

    dup_rows = int(df.astype(str).duplicated().sum())
    uniqueness = round(((len(df) - dup_rows) / max(1, len(df))) * 100, 2)

    col_profiles: List[Dict[str, Any]] = []
    valid_ratios: List[float] = []
    consistency_ratios: List[float] = []

    for col in df.columns:
        series = df[col].replace("", np.nan)
        null_cnt = int(series.isna().sum())
        unique_cnt = int(series.nunique(dropna=True))
        non_null = series.dropna()
        sample_types = {type(v).__name__ for v in non_null.head(200).tolist()}
        type_consistency = 100.0 if len(sample_types) <= 1 else max(40.0, 100.0 - (len(sample_types) - 1) * 20.0)
        consistency_ratios.append(type_consistency)

        num = pd.to_numeric(non_null, errors="coerce")
        is_mostly_numeric = len(non_null) > 0 and num.notna().mean() >= 0.8
        if is_mostly_numeric:
            valid_ratios.append(float(num.notna().mean() * 100.0))
            stats = {
                "min": round(float(num.min()), 2),
                "max": round(float(num.max()), 2),
                "mean": round(float(num.mean()), 2),
                "std": round(float(num.std()) if len(num.dropna()) > 1 else 0.0, 2),
            }
        else:
            valid_ratios.append(100.0)
            stats = {"top_values": non_null.astype(str).value_counts().head(5).to_dict()}

        col_profiles.append({
            "column": str(col),
            "null_count": null_cnt,
            "null_pct": round((null_cnt / max(1, len(df))) * 100, 2),
            "unique_count": unique_cnt,
            "inferred_kind": "numeric" if is_mostly_numeric else "categorical",
            "stats": stats,
        })

    validity = round(float(np.mean(valid_ratios)) if valid_ratios else 100.0, 2)
    consistency = round(float(np.mean(consistency_ratios)) if consistency_ratios else 100.0, 2)

    freshness = 100.0
    if last_refreshed_at:
        ref = last_refreshed_at if last_refreshed_at.tzinfo else last_refreshed_at.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - ref).total_seconds() / 3600.0
        freshness = round(max(20.0, min(100.0, 100.0 - max(0.0, age_hours - 24.0) * 0.5)), 2)

    overall = round(completeness * 0.3 + uniqueness * 0.2 + validity * 0.2 + consistency * 0.15 + freshness * 0.15, 2)
    return {
        "overall_score": overall,
        "dimensions": {
            "completeness": completeness,
            "uniqueness": uniqueness,
            "validity": validity,
            "consistency": consistency,
            "freshness": freshness,
        },
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
        "duplicate_rows": dup_rows,
        "columns": col_profiles,
    }


def evaluate_quality_rule(records: List[Dict[str, Any]], rule_type: str, column: str, params: Dict[str, Any]) -> Dict[str, Any]:
    total = len(records)
    if total == 0:
        return {"passed": True, "score": 100.0, "total_records": 0, "failing_records": 0, "details": {"note": "Empty dataset"}}

    df = pd.DataFrame(records)
    if column and column not in df.columns:
        return {"passed": False, "score": 0.0, "total_records": total, "failing_records": total, "details": {"error": f"Column '{column}' missing"}}

    failing = 0
    details: Dict[str, Any] = {}

    if rule_type == "not_null":
        failing = int(df[column].replace("", np.nan).isna().sum())
    elif rule_type == "unique":
        failing = int(df[column].duplicated().sum())
    elif rule_type == "range":
        vals = pd.to_numeric(df[column], errors="coerce")
        min_v = params.get("min")
        max_v = params.get("max")
        mask = vals.isna()
        if min_v is not None:
            mask = mask | (vals < float(min_v))
        if max_v is not None:
            mask = mask | (vals > float(max_v))
        failing = int(mask.sum())
        details = {"min": min_v, "max": max_v}
    elif rule_type == "regex":
        pattern = str(params.get("pattern", ".*"))
        compiled = re.compile(pattern)
        failing = sum(1 for v in df[column].fillna("").astype(str) if not compiled.match(v))
        details = {"pattern": pattern}
    elif rule_type == "allowed_values":
        allowed = set(params.get("values", []))
        failing = sum(1 for v in df[column] if v not in allowed)
        details = {"allowed": list(allowed)}
    elif rule_type == "drift_check":
        vals = pd.to_numeric(df[column], errors="coerce").dropna()
        ref_mean = float(params.get("reference_mean", vals.mean() if not vals.empty else 0.0))
        max_pct = float(params.get("max_drift_pct", 25.0))
        cur_mean = float(vals.mean()) if not vals.empty else 0.0
        drift_pct = abs(cur_mean - ref_mean) / max(1e-9, abs(ref_mean)) * 100.0 if ref_mean else 0.0
        passed = drift_pct <= max_pct
        score = round(max(0.0, 100.0 - drift_pct), 2)
        return {
            "passed": passed,
            "score": score,
            "total_records": total,
            "failing_records": 0 if passed else total,
            "details": {"current_mean": round(cur_mean, 2), "reference_mean": round(ref_mean, 2), "drift_pct": round(drift_pct, 2)},
        }

    score = round(((total - failing) / total) * 100.0, 2)
    threshold = float(params.get("min_score", 95.0))
    return {
        "passed": score >= threshold,
        "score": score,
        "total_records": total,
        "failing_records": failing,
        "details": details,
    }

"""Composable ETL/ELT data cleaning and transformation engine powered by Pandas & NumPy."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

import numpy as np
import pandas as pd


AVAILABLE_OPERATIONS: List[Dict[str, str]] = [
    {"operation": "drop_duplicates", "label": "Remove Duplicate Rows", "description": "Deduplicate rows across all or selected subset columns."},
    {"operation": "fill_missing", "label": "Fill Missing Values", "description": "Impute nulls using mean, median, mode, ffill, or a constant value."},
    {"operation": "drop_missing", "label": "Drop Missing Rows", "description": "Remove records with null values in selected columns."},
    {"operation": "trim_normalize", "label": "Trim & Standardize Text", "description": "Strip whitespace and optionally apply lower/upper/title casing."},
    {"operation": "cast_type", "label": "Convert Data Type", "description": "Cast a column to numeric, integer, string, or datetime."},
    {"operation": "rename_columns", "label": "Rename / Map Columns", "description": "Map source column names to standardized target names."},
    {"operation": "filter_rows", "label": "Filter Records", "description": "Filter records using eq, neq, gt, gte, lt, lte, or contains."},
    {"operation": "sort_rows", "label": "Sort Records", "description": "Sort dataset ascending or descending by column."},
    {"operation": "aggregate", "label": "Group & Aggregate", "description": "Group by keys and compute sum, mean, min, max, or count."},
    {"operation": "flag_outliers", "label": "Flag Statistical Outliers", "description": "Add boolean outlier column using IQR or Z-score thresholds."},
    {"operation": "normalize_numeric", "label": "Normalize Numeric Scale", "description": "Apply min-max or z-score normalization to numeric columns."},
    {"operation": "calculated_column", "label": "Add Calculated Field", "description": "Derive a new column using safe arithmetic between columns."},
    {"operation": "drop_columns", "label": "Drop Columns", "description": "Remove unneeded or sensitive columns."},
    {"operation": "enrich_date_parts", "label": "Enrich Date Parts", "description": "Extract year, month, quarter, and weekday from a date column."},
]


def _apply_step(df: pd.DataFrame, op: str, cfg: Dict[str, Any]) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()

    if op == "drop_duplicates":
        subset = cfg.get("columns") or None
        return out.drop_duplicates(subset=subset, keep=cfg.get("keep", "first"))

    if op == "fill_missing":
        col = cfg.get("column")
        strategy = cfg.get("strategy", "constant")
        value = cfg.get("value", 0)
        targets = [col] if col and col in out.columns else list(out.columns)
        for c in targets:
            if strategy == "mean" and pd.api.types.is_numeric_dtype(out[c]):
                out[c] = out[c].fillna(out[c].mean())
            elif strategy == "median" and pd.api.types.is_numeric_dtype(out[c]):
                out[c] = out[c].fillna(out[c].median())
            elif strategy == "mode":
                modes = out[c].mode()
                if not modes.empty:
                    out[c] = out[c].fillna(modes.iloc[0])
            elif strategy == "ffill":
                out[c] = out[c].ffill()
            else:
                out[c] = out[c].fillna(value)
        return out

    if op == "drop_missing":
        subset = cfg.get("columns") or None
        return out.dropna(subset=subset)

    if op == "trim_normalize":
        cols = cfg.get("columns") or list(out.select_dtypes(include="object").columns)
        casing = cfg.get("casing", "none")
        for c in cols:
            if c in out.columns:
                series = out[c].astype(str).str.strip()
                if casing == "lower":
                    series = series.str.lower()
                elif casing == "upper":
                    series = series.str.upper()
                elif casing == "title":
                    series = series.str.title()
                out[c] = series
        return out

    if op == "cast_type":
        col = cfg.get("column", "")
        target = cfg.get("target_type", "float")
        if col not in out.columns:
            return out
        if target in {"float", "numeric"}:
            out[col] = pd.to_numeric(out[col], errors="coerce")
        elif target == "int":
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0).astype(int)
        elif target == "string":
            out[col] = out[col].astype(str)
        elif target == "date":
            out[col] = pd.to_datetime(out[col], errors="coerce").dt.strftime("%Y-%m-%d")
        return out

    if op == "rename_columns":
        mapping = cfg.get("mapping", {})
        return out.rename(columns={k: v for k, v in mapping.items() if k in out.columns})

    if op == "filter_rows":
        col = cfg.get("column", "")
        cmp = cfg.get("operator", "eq")
        val = cfg.get("value")
        if col not in out.columns:
            return out
        if cmp == "eq":
            return out[out[col] == val]
        if cmp == "neq":
            return out[out[col] != val]
        if cmp == "contains":
            return out[out[col].astype(str).str.contains(str(val), case=False, na=False)]
        num = pd.to_numeric(out[col], errors="coerce")
        vnum = float(val)
        if cmp == "gt":
            return out[num > vnum]
        if cmp == "gte":
            return out[num >= vnum]
        if cmp == "lt":
            return out[num < vnum]
        if cmp == "lte":
            return out[num <= vnum]
        return out

    if op == "sort_rows":
        col = cfg.get("column", "")
        if col in out.columns:
            return out.sort_values(by=col, ascending=bool(cfg.get("ascending", True)))
        return out

    if op == "aggregate":
        group_by = cfg.get("group_by", [])
        metrics = cfg.get("metrics", {})
        valid_groups = [g for g in group_by if g in out.columns]
        valid_metrics = {k: v for k, v in metrics.items() if k in out.columns}
        if not valid_groups or not valid_metrics:
            return out
        return out.groupby(valid_groups, as_index=False).agg(valid_metrics)

    if op == "flag_outliers":
        col = cfg.get("column", "")
        method = cfg.get("method", "iqr")
        flag_col = cfg.get("flag_column", f"{col}_is_outlier")
        if col not in out.columns:
            return out
        vals = pd.to_numeric(out[col], errors="coerce")
        if method == "zscore":
            std = vals.std()
            if std and std > 0:
                thresh = float(cfg.get("threshold", 3.0))
                out[flag_col] = ((vals - vals.mean()).abs() / std) > thresh
            else:
                out[flag_col] = False
        else:
            q1, q3 = vals.quantile(0.25), vals.quantile(0.75)
            iqr = q3 - q1
            mult = float(cfg.get("multiplier", 1.5))
            out[flag_col] = (vals < (q1 - mult * iqr)) | (vals > (q3 + mult * iqr))
        return out

    if op == "normalize_numeric":
        col = cfg.get("column", "")
        method = cfg.get("method", "minmax")
        new_col = cfg.get("target_column", f"{col}_norm")
        if col not in out.columns:
            return out
        vals = pd.to_numeric(out[col], errors="coerce")
        if method == "zscore":
            std = vals.std()
            out[new_col] = ((vals - vals.mean()) / std).round(4) if std and std > 0 else 0.0
        else:
            span = vals.max() - vals.min()
            out[new_col] = ((vals - vals.min()) / span).round(4) if span and span > 0 else 0.0
        return out

    if op == "calculated_column":
        target = cfg.get("target_column", "calculated")
        left = cfg.get("left_column", "")
        right = cfg.get("right_column", "")
        right_const = cfg.get("right_value")
        arith = cfg.get("operator", "add")
        if left not in out.columns:
            return out
        lv = pd.to_numeric(out[left], errors="coerce").fillna(0)
        if right and right in out.columns:
            rv = pd.to_numeric(out[right], errors="coerce").fillna(0)
        else:
            rv = float(right_const or 0)
        ops: Dict[str, Callable[[Any, Any], Any]] = {
            "add": lambda a, b: a + b,
            "sub": lambda a, b: a - b,
            "mul": lambda a, b: a * b,
            "div": lambda a, b: np.where(b != 0, a / b, 0.0),
        }
        fn = ops.get(arith, ops["add"])
        out[target] = np.round(fn(lv, rv), 4)
        return out

    if op == "drop_columns":
        cols = [c for c in cfg.get("columns", []) if c in out.columns]
        return out.drop(columns=cols)

    if op == "enrich_date_parts":
        col = cfg.get("column", "")
        if col not in out.columns:
            return out
        dt = pd.to_datetime(out[col], errors="coerce")
        out[f"{col}_year"] = dt.dt.year
        out[f"{col}_month"] = dt.dt.month
        out[f"{col}_quarter"] = dt.dt.quarter
        out[f"{col}_weekday"] = dt.dt.day_name()
        return out

    return out


def execute_pipeline(records: List[Dict[str, Any]], steps: List[Dict[str, Any]]) -> Dict[str, Any]:
    df = pd.DataFrame(records)
    input_rows = len(df)
    step_logs: List[Dict[str, Any]] = []

    for idx, step in enumerate(steps):
        if not step.get("is_enabled", True):
            continue
        op = step.get("operation", "")
        cfg = step.get("config", {})
        before = len(df)
        df = _apply_step(df, op, cfg)
        step_logs.append({"step": idx + 1, "operation": op, "rows_before": before, "rows_after": len(df)})

    clean_df = df.replace({np.nan: None})
    result_records = clean_df.to_dict(orient="records")
    return {
        "input_rows": input_rows,
        "output_rows": len(result_records),
        "columns": list(clean_df.columns),
        "steps_executed": step_logs,
        "records": result_records,
    }

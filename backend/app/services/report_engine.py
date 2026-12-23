"""Report Builder query execution engine supporting filters, grouping, calculated fields, aggregations, and KPIs."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def execute_report_config(records: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, Any]:
    if not records:
        return {"columns": [], "rows": [], "kpis": [], "chart_data": [], "total_rows": 0}

    df = pd.DataFrame(records)

    # 1. Filters
    for flt in config.get("filters", []):
        col = flt.get("column", "")
        op = flt.get("operator", "eq")
        val = flt.get("value")
        if col not in df.columns or val in (None, ""):
            continue
        if op == "eq":
            df = df[df[col].astype(str) == str(val)]
        elif op == "neq":
            df = df[df[col].astype(str) != str(val)]
        elif op == "contains":
            df = df[df[col].astype(str).str.contains(str(val), case=False, na=False)]
        else:
            num = pd.to_numeric(df[col], errors="coerce")
            vnum = float(val)
            if op == "gt":
                df = df[num > vnum]
            elif op == "gte":
                df = df[num >= vnum]
            elif op == "lt":
                df = df[num < vnum]
            elif op == "lte":
                df = df[num <= vnum]

    # 2. Calculated fields (safe binary arithmetic only — zero eval())
    for calc in config.get("calculated_fields", []):
        name = calc.get("name", "").strip()
        left = calc.get("left_column", "")
        right = calc.get("right_column", "")
        op = calc.get("operator", "sub")
        if not name or left not in df.columns:
            continue
        lv = pd.to_numeric(df[left], errors="coerce").fillna(0.0)
        rv = pd.to_numeric(df[right], errors="coerce").fillna(0.0) if right in df.columns else float(calc.get("right_value", 0.0))
        if op == "add":
            df[name] = (lv + rv).round(2)
        elif op == "sub":
            df[name] = (lv - rv).round(2)
        elif op == "mul":
            df[name] = (lv * rv).round(2)
        elif op == "div":
            df[name] = np.where(rv != 0, (lv / rv).round(4), 0.0)
        elif op == "pct":
            df[name] = np.where(rv != 0, ((lv / rv) * 100.0).round(2), 0.0)

    # 3. KPI extraction (before grouping for accurate totals)
    kpis: List[Dict[str, Any]] = []
    for kdef in config.get("kpis", []):
        col = kdef.get("column", "")
        agg = kdef.get("agg", "sum")
        label = kdef.get("label") or f"{agg.upper()}({col})"
        if col == "*" or agg == "count":
            kpis.append({"label": label, "value": f"{len(df):,}", "raw": int(len(df))})
        elif col in df.columns:
            num = pd.to_numeric(df[col], errors="coerce").dropna()
            if num.empty:
                val = 0.0
            elif agg == "sum":
                val = float(num.sum())
            elif agg == "avg":
                val = float(num.mean())
            elif agg == "max":
                val = float(num.max())
            elif agg == "min":
                val = float(num.min())
            else:
                val = float(num.sum())
            prefix = kdef.get("prefix", "")
            suffix = kdef.get("suffix", "")
            kpis.append({"label": label, "value": f"{prefix}{val:,.2f}{suffix}", "raw": round(val, 2)})

    if not kpis:
        num_cols = [c for c in df.columns if pd.to_numeric(df[c], errors="coerce").notna().mean() >= 0.8]
        kpis.append({"label": "Total Records", "value": f"{len(df):,}", "raw": len(df)})
        for nc in num_cols[:3]:
            s = pd.to_numeric(df[nc], errors="coerce").sum()
            kpis.append({"label": f"Total {nc.replace('_', ' ').title()}", "value": f"{s:,.2f}", "raw": round(float(s), 2)})

    # 4. Grouping & aggregation
    group_by = [g for g in config.get("group_by", []) if g in df.columns]
    aggregations = config.get("aggregations", {})
    if group_by and aggregations:
        valid_aggs = {k: v for k, v in aggregations.items() if k in df.columns and v in {"sum", "mean", "min", "max", "count"}}
        if valid_aggs:
            work = df.copy()
            for col in valid_aggs:
                if valid_aggs[col] != "count":
                    work[col] = pd.to_numeric(work[col], errors="coerce").fillna(0.0)
            df = work.groupby(group_by, as_index=False).agg(valid_aggs)

    # 5. Sorting
    sort_by = config.get("sort_by", "")
    if sort_by and sort_by in df.columns:
        df = df.sort_values(by=sort_by, ascending=bool(config.get("sort_asc", True)))

    # 6. Column projection
    selected_cols = [c for c in config.get("columns", []) if c in df.columns]
    if selected_cols and not group_by:
        df = df[selected_cols]

    # 7. Chart data (first 30 points)
    chart_cfg = config.get("chart", {})
    chart_data: List[Dict[str, Any]] = []
    if not df.empty:
        x_col = chart_cfg.get("x_axis") if chart_cfg.get("x_axis") in df.columns else df.columns[0]
        y_col = chart_cfg.get("y_axis") if chart_cfg.get("y_axis") in df.columns else (df.columns[1] if len(df.columns) > 1 else df.columns[0])
        chart_df = df.head(30)[[x_col, y_col]].copy()
        chart_data = chart_df.replace({np.nan: None}).to_dict(orient="records")

    clean_df = df.replace({np.nan: None})
    limit = int(config.get("limit", 1000))
    rows = clean_df.head(limit).to_dict(orient="records")
    return {
        "columns": list(clean_df.columns),
        "rows": rows,
        "kpis": kpis,
        "chart_data": chart_data,
        "total_rows": len(clean_df),
    }


def diff_report_configs(old_cfg: Dict[str, Any], new_cfg: Dict[str, Any]) -> Dict[str, Any]:
    keys = sorted(set(old_cfg.keys()) | set(new_cfg.keys()))
    changes = []
    for k in keys:
        if old_cfg.get(k) != new_cfg.get(k):
            changes.append({"field": k, "before": old_cfg.get(k), "after": new_cfg.get(k)})
    return {"changed_count": len(changes), "changes": changes}

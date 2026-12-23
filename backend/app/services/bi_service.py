"""Business Intelligence dashboard widget query engine and period-comparison analytics."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def compute_widget_data(records: List[Dict[str, Any]], widget_type: str, config: Dict[str, Any]) -> Dict[str, Any]:
    if not records:
        return {"widget_type": widget_type, "data": [], "summary": {}}
    df = pd.DataFrame(records)

    # Optional inline filter
    flt_col = config.get("filter_column")
    flt_val = config.get("filter_value")
    if flt_col in df.columns and flt_val not in (None, "", "all"):
        df = df[df[flt_col].astype(str) == str(flt_val)]

    if widget_type == "kpi":
        col = config.get("metric_column", "")
        agg = config.get("agg", "sum")
        if col not in df.columns:
            return {"widget_type": "kpi", "value": len(df), "formatted": f"{len(df):,}", "delta_pct": 0.0}
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        if vals.empty:
            return {"widget_type": "kpi", "value": 0, "formatted": "0", "delta_pct": 0.0}
        val = float(vals.sum() if agg == "sum" else vals.mean() if agg == "avg" else vals.max() if agg == "max" else vals.min())
        half = max(1, len(vals) // 2)
        prev = float(vals.iloc[:half].sum() if agg == "sum" else vals.iloc[:half].mean())
        curr = float(vals.iloc[half:].sum() if agg == "sum" else vals.iloc[half:].mean())
        delta = round(((curr - prev) / abs(prev)) * 100.0, 1) if prev else 0.0
        prefix = config.get("prefix", "")
        suffix = config.get("suffix", "")
        return {
            "widget_type": "kpi",
            "value": round(val, 2),
            "formatted": f"{prefix}{val:,.2f}{suffix}",
            "delta_pct": delta,
        }

    x_col = config.get("x_axis") or config.get("category_column") or df.columns[0]
    y_col = config.get("y_axis") or config.get("metric_column") or (df.columns[1] if len(df.columns) > 1 else df.columns[0])
    if x_col not in df.columns:
        x_col = df.columns[0]
    if y_col not in df.columns:
        y_col = df.columns[0]

    if widget_type == "table":
        clean = df.head(int(config.get("limit", 25))).replace({np.nan: None})
        return {"widget_type": "table", "columns": list(clean.columns), "rows": clean.to_dict(orient="records")}

    if widget_type in {"scatter"}:
        sx = pd.to_numeric(df[x_col], errors="coerce")
        sy = pd.to_numeric(df[y_col], errors="coerce")
        pts = [{"x": round(float(a), 2), "y": round(float(b), 2)} for a, b in zip(sx, sy) if pd.notna(a) and pd.notna(b)]
        return {"widget_type": widget_type, "x_label": x_col, "y_label": y_col, "data": pts[:150]}

    if widget_type == "histogram":
        vals = pd.to_numeric(df[y_col], errors="coerce").dropna()
        if vals.empty:
            return {"widget_type": "histogram", "data": []}
        counts, edges = np.histogram(vals, bins=min(10, max(4, len(vals) // 4)))
        bins = [{"name": f"{edges[i]:.0f}-{edges[i+1]:.0f}", "value": int(counts[i])} for i in range(len(counts))]
        return {"widget_type": "histogram", "x_label": y_col, "data": bins}

    # Grouped bar / line / area / pie / donut
    work = df.copy()
    work[y_col] = pd.to_numeric(work[y_col], errors="coerce").fillna(0.0)
    agg_fn = config.get("agg", "sum")
    if agg_fn not in {"sum", "mean", "max", "min", "count"}:
        agg_fn = "sum"
    grouped = work.groupby(x_col, as_index=False)[y_col].agg(agg_fn)
    if widget_type in {"bar", "pie", "donut"}:
        grouped = grouped.sort_values(by=y_col, ascending=False).head(15)
    else:
        grouped = grouped.sort_values(by=x_col).head(30)
    data = [
        {"name": str(row[x_col]), "value": round(float(row[y_col]), 2)}
        for _, row in grouped.iterrows()
    ]
    return {"widget_type": widget_type, "x_label": x_col, "y_label": y_col, "data": data}

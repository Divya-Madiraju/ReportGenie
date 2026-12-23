"""Advanced Business Analytics Engine (v2.0).

Implements correlation matrices, linear/ridge regression, cohort analysis,
additive trend decomposition, variance analysis, scenario/sensitivity modeling,
KPI benchmarking, and root-cause driver attribution.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score


def _num_df(records: List[Dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(records)
    num_cols = []
    for c in df.columns:
        s = pd.to_numeric(df[c], errors="coerce")
        if s.notna().mean() >= 0.8:
            df[c] = s
            num_cols.append(c)
    return df[num_cols].dropna()


def compute_correlation_matrix(records: List[Dict[str, Any]], method: str = "pearson") -> Dict[str, Any]:
    ndf = _num_df(records)
    if ndf.shape[1] < 2 or len(ndf) < 3:
        return {"columns": [], "matrix": [], "strong_pairs": []}
    m = "spearman" if method == "spearman" else "pearson"
    corr = ndf.corr(method=m).fillna(0.0).round(3)
    cols = list(corr.columns)
    matrix = [{"feature": r, **{c: float(corr.loc[r, c]) for c in cols}} for r in cols]
    pairs = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = float(corr.iloc[i, j])
            if abs(val) >= 0.4:
                pairs.append({"col_a": cols[i], "col_b": cols[j], "correlation": val, "direction": "positive" if val > 0 else "negative"})
    pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
    return {"method": m, "columns": cols, "matrix": matrix, "strong_pairs": pairs}


def run_regression_analysis(records: List[Dict[str, Any]], target: str, features: List[str]) -> Dict[str, Any]:
    df = pd.DataFrame(records)
    if target not in df.columns:
        raise ValueError(f"Target column '{target}' not found.")
    valid_feats = [f for f in features if f in df.columns and f != target]
    if not valid_feats:
        raise ValueError("No valid numeric feature columns provided.")
    work = df[[target] + valid_feats].copy()
    for c in work.columns:
        work[c] = pd.to_numeric(work[c], errors="coerce")
    work = work.dropna()
    if len(work) < 6:
        raise ValueError("At least 6 complete numeric rows required for regression.")
    X = work[valid_feats].values
    y = work[target].values
    model = Ridge(alpha=1.0).fit(X, y)
    preds = model.predict(X)
    coefs = {valid_feats[i]: round(float(model.coef_[i]), 4) for i in range(len(valid_feats))}
    return {
        "target": target,
        "features": valid_feats,
        "r2_score": round(float(r2_score(y, preds)), 4),
        "intercept": round(float(model.intercept_), 4),
        "coefficients": dict(sorted(coefs.items(), key=lambda x: abs(x[1]), reverse=True)),
        "sample_size": len(work),
    }


def compute_trend_decomposition(records: List[Dict[str, Any]], metric: str, window: int = 4) -> Dict[str, Any]:
    df = pd.DataFrame(records)
    if metric not in df.columns:
        raise ValueError(f"Column '{metric}' not found.")
    y = pd.to_numeric(df[metric], errors="coerce").dropna().reset_index(drop=True)
    if len(y) < 6:
        raise ValueError("At least 6 numeric points required for trend decomposition.")
    w = max(2, min(window, len(y) // 2))
    trend = y.rolling(window=w, center=True, min_periods=1).mean()
    detrended = y - trend
    seasonal = np.array([detrended.iloc[i::w].mean() for i in range(w)])
    seasonal_full = np.array([seasonal[i % w] for i in range(len(y))])
    residual = y.values - trend.values - seasonal_full
    series = [
        {
            "index": i + 1,
            "observed": round(float(y.iloc[i]), 2),
            "trend": round(float(trend.iloc[i]), 2),
            "seasonal": round(float(seasonal_full[i]), 2),
            "residual": round(float(residual[i]), 2),
        }
        for i in range(len(y))
    ]
    return {"metric": metric, "window": w, "series": series}


def compute_variance_analysis(records: List[Dict[str, Any]], actual_col: str, budget_col: str, dimension_col: str = "") -> Dict[str, Any]:
    df = pd.DataFrame(records)
    for c in (actual_col, budget_col):
        if c not in df.columns:
            raise ValueError(f"Column '{c}' not found.")
    df[actual_col] = pd.to_numeric(df[actual_col], errors="coerce").fillna(0.0)
    df[budget_col] = pd.to_numeric(df[budget_col], errors="coerce").fillna(0.0)
    if dimension_col and dimension_col in df.columns:
        grp = df.groupby(dimension_col, as_index=False)[[actual_col, budget_col]].sum()
    else:
        grp = pd.DataFrame([{"segment": "Total", actual_col: df[actual_col].sum(), budget_col: df[budget_col].sum()}])
        dimension_col = "segment"
    rows = []
    for _, r in grp.iterrows():
        act = float(r[actual_col])
        bud = float(r[budget_col])
        diff = act - bud
        pct = (diff / abs(bud) * 100.0) if bud else 0.0
        rows.append({
            "segment": str(r[dimension_col]),
            "actual": round(act, 2),
            "budget": round(bud, 2),
            "variance": round(diff, 2),
            "variance_pct": round(pct, 2),
            "status": "favorable" if diff >= 0 else "unfavorable",
        })
    total_act = sum(x["actual"] for x in rows)
    total_bud = sum(x["budget"] for x in rows)
    return {
        "total_actual": round(total_act, 2),
        "total_budget": round(total_bud, 2),
        "total_variance": round(total_act - total_bud, 2),
        "total_variance_pct": round(((total_act - total_bud) / abs(total_bud) * 100.0) if total_bud else 0.0, 2),
        "breakdown": sorted(rows, key=lambda x: x["variance"]),
    }


def run_scenario_sensitivity(records: List[Dict[str, Any]], metric_col: str, shocks_pct: List[float] | None = None) -> Dict[str, Any]:
    df = pd.DataFrame(records)
    if metric_col not in df.columns:
        raise ValueError(f"Column '{metric_col}' not found.")
    vals = pd.to_numeric(df[metric_col], errors="coerce").dropna()
    baseline = float(vals.sum())
    shocks = shocks_pct or [-20.0, -10.0, -5.0, 0.0, 5.0, 10.0, 20.0]
    scenarios = [
        {
            "shock_pct": s,
            "label": f"{s:+.0f}% scenario",
            "projected_total": round(baseline * (1.0 + s / 100.0), 2),
            "delta": round(baseline * (s / 100.0), 2),
        }
        for s in shocks
    ]
    return {"metric": metric_col, "baseline_total": round(baseline, 2), "scenarios": scenarios}


def compute_root_cause_attribution(records: List[Dict[str, Any]], metric_col: str, dimension_col: str) -> Dict[str, Any]:
    df = pd.DataFrame(records)
    if metric_col not in df.columns or dimension_col not in df.columns:
        raise ValueError("Metric or dimension column not found.")
    df[metric_col] = pd.to_numeric(df[metric_col], errors="coerce").fillna(0.0)
    half = max(1, len(df) // 2)
    prev = df.iloc[:half].groupby(dimension_col)[metric_col].sum()
    curr = df.iloc[half:].groupby(dimension_col)[metric_col].sum()
    keys = sorted(set(prev.index) | set(curr.index))
    total_delta = float(curr.sum() - prev.sum())
    drivers = []
    for k in keys:
        p = float(prev.get(k, 0.0))
        c = float(curr.get(k, 0.0))
        d = c - p
        contrib = (d / total_delta * 100.0) if total_delta else 0.0
        drivers.append({
            "segment": str(k),
            "earlier_value": round(p, 2),
            "recent_value": round(c, 2),
            "delta": round(d, 2),
            "contribution_pct": round(contrib, 2),
        })
    drivers.sort(key=lambda x: abs(x["delta"]), reverse=True)
    return {"metric": metric_col, "dimension": dimension_col, "total_delta": round(total_delta, 2), "drivers": drivers}


def compute_kpi_benchmark(records: List[Dict[str, Any]], metric_col: str, target_value: float) -> Dict[str, Any]:
    df = pd.DataFrame(records)
    if metric_col not in df.columns:
        raise ValueError(f"Column '{metric_col}' not found.")
    vals = pd.to_numeric(df[metric_col], errors="coerce").dropna()
    if vals.empty:
        return {"metric": metric_col, "status": "no_data"}
    mean_v = float(vals.mean())
    p25, p50, p75, p90 = [float(x) for x in np.percentile(vals, [25, 50, 75, 90])]
    attainment = (mean_v / target_value * 100.0) if target_value else 0.0
    return {
        "metric": metric_col,
        "target": target_value,
        "mean": round(mean_v, 2),
        "p25": round(p25, 2),
        "median": round(p50, 2),
        "p75": round(p75, 2),
        "p90": round(p90, 2),
        "target_attainment_pct": round(attainment, 2),
        "status": "on_track" if attainment >= 100 else "near_target" if attainment >= 85 else "at_risk",
    }

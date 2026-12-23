"""Local AI & Machine Learning analytics engine.

Provides zero-external-API-key enterprise intelligence:
- Executive report summarization & statistical interpretation
- Automated business insight extraction
- Anomaly detection (Z-score, IQR, Isolation Forest, Local Outlier Factor)
- Time-series forecasting (Holt-Winters exponential smoothing, Ridge regression trend)
- Predictive classification (RandomForest / LogisticRegression) with evaluation metrics
- Smart report & KPI recommendations
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.neighbors import LocalOutlierFactor


def _numeric_columns(df: pd.DataFrame) -> List[str]:
    cols = []
    for c in df.columns:
        num = pd.to_numeric(df[c], errors="coerce")
        if num.notna().mean() >= 0.8 and num.nunique(dropna=True) > 1:
            cols.append(c)
    return cols


def _categorical_columns(df: pd.DataFrame, numeric_cols: List[str]) -> List[str]:
    return [c for c in df.columns if c not in numeric_cols]


def generate_executive_summary(dataset_name: str, records: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not records:
        return {"summary": f"Dataset '{dataset_name}' has no records to summarize.", "key_findings": [], "metrics": []}
    df = pd.DataFrame(records)
    num_cols = _numeric_columns(df)
    cat_cols = _categorical_columns(df, num_cols)

    metrics = []
    findings = []
    for col in num_cols[:5]:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if s.empty:
            continue
        mean_v, med_v, std_v = float(s.mean()), float(s.median()), float(s.std()) if len(s) > 1 else 0.0
        half = max(1, len(s) // 2)
        first_avg = float(s.iloc[:half].mean())
        second_avg = float(s.iloc[half:].mean())
        pct_change = ((second_avg - first_avg) / abs(first_avg) * 100.0) if first_avg else 0.0
        trend_word = "increased" if pct_change > 2 else "decreased" if pct_change < -2 else "remained stable"
        metrics.append({
            "column": col,
            "total": round(float(s.sum()), 2),
            "mean": round(mean_v, 2),
            "median": round(med_v, 2),
            "std": round(std_v, 2),
            "min": round(float(s.min()), 2),
            "max": round(float(s.max()), 2),
            "period_change_pct": round(pct_change, 2),
        })
        findings.append(
            f"{col.replace('_', ' ').title()} totals {s.sum():,.2f} (avg {mean_v:,.2f}, median {med_v:,.2f}) and {trend_word} by {pct_change:+.1f}% across the second half of records."
        )

    for cc in cat_cols[:2]:
        vc = df[cc].dropna().astype(str).value_counts()
        if not vc.empty:
            top_name, top_cnt = vc.index[0], int(vc.iloc[0])
            share = (top_cnt / max(1, len(df))) * 100.0
            findings.append(f"Top {cc.replace('_', ' ')} segment is '{top_name}' representing {share:.1f}% ({top_cnt} records).")

    headline = (
        f"Dataset '{dataset_name}' comprises {len(df):,} records across {df.shape[1]} attributes "
        f"({len(num_cols)} numeric metrics, {len(cat_cols)} categorical dimensions). "
        + (findings[0] if findings else "")
    )
    return {"summary": headline, "key_findings": findings, "metrics": metrics}


def extract_business_insights(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if len(records) < 4:
        return []
    df = pd.DataFrame(records)
    num_cols = _numeric_columns(df)
    cat_cols = _categorical_columns(df, num_cols)
    insights: List[Dict[str, Any]] = []

    for col in num_cols[:4]:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(s) < 6:
            continue
        half = len(s) // 2
        prev, curr = s.iloc[:half], s.iloc[half:]
        prev_m, curr_m = float(prev.mean()), float(curr.mean())
        pct = ((curr_m - prev_m) / abs(prev_m) * 100.0) if prev_m else 0.0
        if abs(pct) >= 8.0:
            sev = "high" if abs(pct) >= 25 else "medium"
            direction = "growth" if pct > 0 else "decline"
            insights.append({
                "category": f"performance_{direction}",
                "severity": sev,
                "title": f"Significant {col.replace('_', ' ').title()} {direction.title()} ({pct:+.1f}%)",
                "explanation": f"Average {col} moved from {prev_m:,.2f} in the earlier window to {curr_m:,.2f} in the recent window ({pct:+.1f}% change).",
                "evidence": {"column": col, "earlier_mean": round(prev_m, 2), "recent_mean": round(curr_m, 2), "change_pct": round(pct, 2)},
            })

        # Volatility / dispersion insight
        cv = float(s.std() / max(1e-9, abs(s.mean()))) if s.mean() else 0.0
        if cv > 0.65:
            insights.append({
                "category": "risk_volatility",
                "severity": "medium",
                "title": f"High Volatility Detected in {col.replace('_', ' ').title()}",
                "explanation": f"Coefficient of variation is {cv:.2f}, signaling wide dispersion and potential outliers or seasonal swings.",
                "evidence": {"column": col, "cv": round(cv, 3), "min": round(float(s.min()), 2), "max": round(float(s.max()), 2)},
            })

    # Correlation discovery
    if len(num_cols) >= 2:
        c1, c2 = num_cols[0], num_cols[1]
        s1 = pd.to_numeric(df[c1], errors="coerce")
        s2 = pd.to_numeric(df[c2], errors="coerce")
        valid = pd.concat([s1, s2], axis=1).dropna()
        if len(valid) >= 6:
            r, pval = stats.pearsonr(valid.iloc[:, 0], valid.iloc[:, 1])
            if abs(r) >= 0.55 and pval < 0.05:
                insights.append({
                    "category": "correlation",
                    "severity": "info",
                    "title": f"Strong Correlation: {c1.replace('_', ' ').title()} vs {c2.replace('_', ' ').title()} (r={r:.2f})",
                    "explanation": f"A statistically significant {'positive' if r > 0 else 'negative'} linear relationship (p={pval:.4f}) exists between {c1} and {c2}.",
                    "evidence": {"col_a": c1, "col_b": c2, "pearson_r": round(float(r), 3), "p_value": round(float(pval), 5)},
                })

    # Top segment concentration
    if cat_cols and num_cols:
        cc, nc = cat_cols[0], num_cols[0]
        work = df[[cc, nc]].copy()
        work[nc] = pd.to_numeric(work[nc], errors="coerce").fillna(0.0)
        grp = work.groupby(cc)[nc].sum().sort_values(ascending=False)
        if not grp.empty and grp.sum() > 0:
            share = float(grp.iloc[0] / grp.sum() * 100.0)
            if share >= 35.0:
                insights.append({
                    "category": "concentration",
                    "severity": "info",
                    "title": f"Segment Concentration in '{grp.index[0]}' ({share:.1f}%)",
                    "explanation": f"'{grp.index[0]}' accounts for {share:.1f}% of total {nc.replace('_', ' ')}. Monitor dependency risk across {cc}.",
                    "evidence": {"dimension": cc, "top_segment": str(grp.index[0]), "share_pct": round(share, 2)},
                })

    return insights


def detect_anomalies(records: List[Dict[str, Any]], metric_column: str, method: str = "isolation_forest") -> List[Dict[str, Any]]:
    if len(records) < 5:
        return []
    df = pd.DataFrame(records)
    if metric_column not in df.columns:
        raise ValueError(f"Column '{metric_column}' not found in dataset.")
    vals = pd.to_numeric(df[metric_column], errors="coerce")
    valid_mask = vals.notna()
    clean_vals = vals[valid_mask].values.astype(float)
    if len(clean_vals) < 5:
        return []

    expected = float(np.median(clean_vals))
    std = float(np.std(clean_vals)) or 1.0
    indices = np.where(valid_mask.values)[0]
    results: List[Dict[str, Any]] = []

    if method == "zscore":
        scores = np.abs((clean_vals - np.mean(clean_vals)) / std)
        flagged = scores > 2.2
    elif method == "iqr":
        q1, q3 = np.percentile(clean_vals, [25, 75])
        iqr = max(1e-9, q3 - q1)
        scores = np.maximum(0.0, np.maximum(q1 - clean_vals, clean_vals - q3) / iqr)
        flagged = (clean_vals < (q1 - 1.5 * iqr)) | (clean_vals > (q3 + 1.5 * iqr))
    elif method == "lof":
        n_neighbors = min(10, max(2, len(clean_vals) - 2))
        lof = LocalOutlierFactor(n_neighbors=n_neighbors, contamination=0.1)
        preds = lof.fit_predict(clean_vals.reshape(-1, 1))
        scores = -lof.negative_outlier_factor_
        flagged = preds == -1
    else:
        iso = IsolationForest(contamination=0.1, random_state=42)
        preds = iso.fit_predict(clean_vals.reshape(-1, 1))
        raw_scores = -iso.score_samples(clean_vals.reshape(-1, 1))
        scores = raw_scores
        flagged = preds == -1

    for pos, is_anom in enumerate(flagged):
        if not is_anom:
            continue
        idx = int(indices[pos])
        obs = float(clean_vals[pos])
        z = abs(obs - expected) / std
        sev = "high" if z >= 2.8 else "medium" if z >= 1.8 else "low"
        direction = "above" if obs > expected else "below"
        ctx = {k: str(v) for k, v in records[idx].items() if k != metric_column}
        results.append({
            "record_index": idx,
            "observed_value": round(obs, 2),
            "expected_value": round(expected, 2),
            "anomaly_score": round(float(scores[pos]), 4),
            "severity": sev,
            "explanation": f"Observed {metric_column} value {obs:,.2f} deviates significantly {direction} median {expected:,.2f} ({z:.1f}σ).",
            "context": dict(list(ctx.items())[:5]),
        })
    return results


def forecast_series(
    records: List[Dict[str, Any]],
    metric_column: str,
    date_column: str = "",
    horizon: int = 6,
    method: str = "holt_winters",
) -> Dict[str, Any]:
    if len(records) < 4:
        raise ValueError("At least 4 records are required to generate a forecast.")
    df = pd.DataFrame(records)
    if metric_column not in df.columns:
        raise ValueError(f"Metric column '{metric_column}' not found.")

    work = df.copy()
    work["_y"] = pd.to_numeric(work[metric_column], errors="coerce")
    work = work.dropna(subset=["_y"])
    if date_column and date_column in work.columns:
        work = work.sort_values(by=date_column)
        labels = [str(v) for v in work[date_column].tolist()]
    else:
        labels = [f"T+{i+1}" for i in range(len(work))]

    y = work["_y"].values.astype(float)
    n = len(y)
    horizon = max(1, min(24, horizon))

    if method == "ridge":
        X = np.arange(n).reshape(-1, 1)
        model = Ridge(alpha=1.0)
        model.fit(X, y)
        fitted = model.predict(X)
        future_x = np.arange(n, n + horizon).reshape(-1, 1)
        preds = model.predict(future_x)
    else:
        # Double exponential smoothing (Holt linear trend)
        alpha, beta = 0.55, 0.2
        level = y[0]
        trend = (y[1] - y[0]) if n > 1 else 0.0
        fitted = np.zeros(n)
        fitted[0] = level
        for i in range(1, n):
            prev_level = level
            level = alpha * y[i] + (1 - alpha) * (level + trend)
            trend = beta * (level - prev_level) + (1 - beta) * trend
            fitted[i] = level
        preds = np.array([level + (h + 1) * trend for h in range(horizon)])

    residuals = y - fitted
    rmse = float(np.sqrt(mean_squared_error(y, fitted)))
    mae = float(mean_absolute_error(y, fitted))
    ci = 1.96 * rmse

    series = [
        {"period": labels[i], "actual": round(float(y[i]), 2), "predicted": round(float(fitted[i]), 2), "lower": None, "upper": None, "is_forecast": False}
        for i in range(n)
    ]
    for h in range(horizon):
        pv = float(preds[h])
        spread = ci * (1.0 + 0.12 * h)
        series.append({
            "period": f"Forecast +{h+1}",
            "actual": None,
            "predicted": round(pv, 2),
            "lower": round(pv - spread, 2),
            "upper": round(pv + spread, 2),
            "is_forecast": True,
        })

    return {
        "metric_column": metric_column,
        "date_column": date_column,
        "method": method,
        "horizon": horizon,
        "metrics": {"rmse": round(rmse, 2), "mae": round(mae, 2), "observations": n},
        "series": series,
    }


def train_predictive_model(records: List[Dict[str, Any]], target_column: str) -> Dict[str, Any]:
    if len(records) < 15:
        raise ValueError("Need at least 15 records to train a predictive classification model.")
    df = pd.DataFrame(records)
    if target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' not found.")
    y = df[target_column].astype(str)
    if y.nunique() < 2:
        raise ValueError("Target column must have at least 2 distinct classes.")
    feat_df = df.drop(columns=[target_column]).copy()
    num_feats = []
    for c in feat_df.columns:
        num = pd.to_numeric(feat_df[c], errors="coerce")
        if num.notna().mean() >= 0.7:
            feat_df[c] = num.fillna(num.median())
            num_feats.append(c)
    if not num_feats:
        raise ValueError("No numeric feature columns available for model training.")

    X = feat_df[num_feats].values
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)
    clf = RandomForestClassifier(n_estimators=80, max_depth=8, random_state=42)
    clf.fit(X_train, y_train)
    preds = clf.predict(X_test)
    acc = float(accuracy_score(y_test, preds))
    f1 = float(f1_score(y_test, preds, average="weighted", zero_division=0))
    importances = {num_feats[i]: round(float(clf.feature_importances_[i]), 4) for i in range(len(num_feats))}
    return {
        "algorithm": "RandomForestClassifier",
        "target_column": target_column,
        "features": num_feats,
        "metrics": {"accuracy": round(acc, 4), "f1_weighted": round(f1, 4), "train_size": len(X_train), "test_size": len(X_test)},
        "feature_importance": dict(sorted(importances.items(), key=lambda x: x[1], reverse=True)),
    }


def recommend_reports(dataset_name: str, columns: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    col_names = [c["name"] for c in columns]
    num_cols = [c["name"] for c in columns if c.get("type") in {"integer", "float"}]
    cat_cols = [c["name"] for c in columns if c.get("type") == "string"]
    date_cols = [c["name"] for c in columns if c.get("type") == "date" or "date" in c["name"].lower() or "month" in c["name"].lower()]

    recs: List[Dict[str, Any]] = []
    if num_cols and cat_cols:
        recs.append({
            "title": f"{dataset_name} Breakdown by {cat_cols[0].replace('_', ' ').title()}",
            "report_type": "summary",
            "chart_type": "bar",
            "config": {"group_by": [cat_cols[0]], "aggregations": {num_cols[0]: "sum"}, "chart": {"x_axis": cat_cols[0], "y_axis": num_cols[0]}},
            "reason": f"Compares key numeric metric '{num_cols[0]}' across primary dimension '{cat_cols[0]}'.",
        })
    if num_cols and date_cols:
        recs.append({
            "title": f"{dataset_name} Trend Over Time",
            "report_type": "performance",
            "chart_type": "line",
            "config": {"sort_by": date_cols[0], "sort_asc": True, "chart": {"x_axis": date_cols[0], "y_axis": num_cols[0]}},
            "reason": f"Tracks '{num_cols[0]}' trajectory along '{date_cols[0]}' for forecasting and anomaly checks.",
        })
    if num_cols:
        recs.append({
            "title": f"{dataset_name} Executive KPI Snapshot",
            "report_type": "executive",
            "chart_type": "area",
            "config": {"columns": col_names[:8], "kpis": [{"column": nc, "agg": "sum", "label": f"Total {nc.replace('_', ' ').title()}"} for nc in num_cols[:4]]},
            "reason": "Summarizes top-line totals across detected numeric KPIs.",
        })
    return recs

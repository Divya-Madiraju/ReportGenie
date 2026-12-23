"""ReportGenie v2.0 Data-Grounded AI Narrative, Comparison Explanation, Smart Charts & Q&A Engine."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from app.services.ai_engine import extract_business_insights, generate_executive_summary


def generate_narrative_brief(dataset_name: str, records: List[Dict[str, Any]], audience: str = "executive") -> Dict[str, Any]:
    base = generate_executive_summary(dataset_name, records)
    insights = extract_business_insights(records)
    tone = "strategic KPI outcomes and board-level risk signals" if audience == "executive" else "granular metric distributions and variance drivers"
    paragraphs = [
        f"Prepared for {audience} review focusing on {tone}.",
        base["summary"],
    ]
    for ins in insights[:3]:
        paragraphs.append(f"{ins['title']}: {ins['explanation']}")
    return {
        "audience": audience,
        "dataset_name": dataset_name,
        "narrative": "\n\n".join(paragraphs),
        "bullet_highlights": base["key_findings"],
        "risk_count": sum(1 for i in insights if i["severity"] in {"high", "medium"}),
    }


def explain_report_comparison(name_a: str, rows_a: List[Dict[str, Any]], name_b: str, rows_b: List[Dict[str, Any]]) -> Dict[str, Any]:
    da = pd.DataFrame(rows_a)
    db_df = pd.DataFrame(rows_b)
    common = [c for c in da.columns if c in db_df.columns]
    deltas = []
    for c in common:
        sa = pd.to_numeric(da[c], errors="coerce").dropna()
        sb = pd.to_numeric(db_df[c], errors="coerce").dropna()
        if sa.empty or sb.empty:
            continue
        ta, tb = float(sa.sum()), float(sb.sum())
        diff = tb - ta
        pct = (diff / abs(ta) * 100.0) if ta else 0.0
        deltas.append({"metric": c, "baseline_total": round(ta, 2), "comparison_total": round(tb, 2), "delta": round(diff, 2), "delta_pct": round(pct, 2)})
    deltas.sort(key=lambda x: abs(x["delta_pct"]), reverse=True)
    headline = (
        f"Comparing '{name_b}' vs '{name_a}': {deltas[0]['metric']} shifted {deltas[0]['delta_pct']:+.1f}% ({deltas[0]['delta']:+,.2f})."
        if deltas else f"No overlapping numeric metrics found between '{name_a}' and '{name_b}'."
    )
    return {"headline": headline, "metric_deltas": deltas, "row_count_delta": len(rows_b) - len(rows_a)}


def recommend_charts(records: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    if not records:
        return []
    df = pd.DataFrame(records)
    num_cols = [c for c in df.columns if pd.to_numeric(df[c], errors="coerce").notna().mean() >= 0.8]
    cat_cols = [c for c in df.columns if c not in num_cols]
    recs = []
    if cat_cols and num_cols:
        uniq = int(df[cat_cols[0]].nunique())
        recs.append({"chart_type": "donut" if uniq <= 6 else "bar", "x_axis": cat_cols[0], "y_axis": num_cols[0], "rationale": f"{uniq} distinct '{cat_cols[0]}' values make a {'donut' if uniq <= 6 else 'bar'} chart ideal for comparing '{num_cols[0]}'."})
    if len(num_cols) >= 2:
        recs.append({"chart_type": "scatter", "x_axis": num_cols[0], "y_axis": num_cols[1], "rationale": f"Visualize correlation and outliers between '{num_cols[0]}' and '{num_cols[1]}'."})
    if num_cols:
        recs.append({"chart_type": "histogram", "x_axis": num_cols[0], "y_axis": num_cols[0], "rationale": f"Inspect value distribution and skewness of '{num_cols[0]}'."})
    return recs


def answer_dataset_question(dataset_name: str, records: List[Dict[str, Any]], question: str) -> Dict[str, Any]:
    if not records:
        return {"question": question, "answer": f"Dataset '{dataset_name}' has no rows.", "evidence": {}}
    df = pd.DataFrame(records)
    q = question.lower()
    num_cols = [c for c in df.columns if pd.to_numeric(df[c], errors="coerce").notna().mean() >= 0.8]
    matched_num = next((c for c in num_cols if c.lower() in q or c.lower().replace("_", " ") in q), num_cols[0] if num_cols else None)
    if not matched_num:
        return {"question": question, "answer": f"Dataset '{dataset_name}' contains {len(df)} records across columns: {', '.join(df.columns)}.", "evidence": {"row_count": len(df)}}
    vals = pd.to_numeric(df[matched_num], errors="coerce").dropna()
    if any(k in q for k in ["average", "mean", "avg"]):
        v = float(vals.mean())
        ans = f"The average {matched_num.replace('_', ' ')} in '{dataset_name}' is {v:,.2f} across {len(vals)} records."
        return {"question": question, "answer": ans, "evidence": {"metric": matched_num, "average": round(v, 2)}}
    if any(k in q for k in ["max", "highest", "peak", "largest"]):
        v = float(vals.max())
        ans = f"The maximum {matched_num.replace('_', ' ')} in '{dataset_name}' is {v:,.2f}."
        return {"question": question, "answer": ans, "evidence": {"metric": matched_num, "max": round(v, 2)}}
    if any(k in q for k in ["min", "lowest", "smallest"]):
        v = float(vals.min())
        ans = f"The minimum {matched_num.replace('_', ' ')} in '{dataset_name}' is {v:,.2f}."
        return {"question": question, "answer": ans, "evidence": {"metric": matched_num, "min": round(v, 2)}}
    total = float(vals.sum())
    ans = f"Total {matched_num.replace('_', ' ')} in '{dataset_name}' is {total:,.2f} (average {vals.mean():,.2f}, median {vals.median():,.2f}, n={len(vals)})."
    return {"question": question, "answer": ans, "evidence": {"metric": matched_num, "total": round(total, 2), "mean": round(float(vals.mean()), 2), "count": len(vals)}}

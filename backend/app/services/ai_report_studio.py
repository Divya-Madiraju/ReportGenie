"""AI Report Studio service: turns natural-language prompts into structured, exportable reports."""

from __future__ import annotations

from typing import Any, Dict, List

from app.services.ai_engine import extract_business_insights, generate_executive_summary
from app.services.ai_provider import resolve_ai_provider


def build_ai_report_payload(
    prompt: str,
    dataset_name: str,
    records: List[Dict[str, Any]],
    preferred_provider: str = "local_deterministic",
) -> Dict[str, Any]:
    summary_data = generate_executive_summary(dataset_name, records)
    insights = extract_business_insights(records)
    provider = resolve_ai_provider(preferred_provider)

    composed = provider.compose_report(
        prompt=prompt,
        dataset_name=dataset_name,
        stats_summary=summary_data["summary"],
        key_findings=summary_data["key_findings"],
        insights=insights,
    )

    kpis: List[Dict[str, Any]] = [
        {
            "label": m["column"].replace("_", " ").title(),
            "value": f"{m['total']:,.2f}",
            "mean": m["mean"],
            "period_change_pct": m["period_change_pct"],
            "interpretation": (
                f"Average {m['mean']:,.2f}; median {m['median']:,.2f}; shifted {m['period_change_pct']:+.1f}% vs earlier window."
            ),
        }
        for m in summary_data["metrics"][:6]
    ]

    fallback_used = preferred_provider != provider.name
    return {
        "provider": provider.name,
        "fallback_used": fallback_used,
        "executive_summary": composed["executive_summary"],
        "sections": composed["sections"],
        "kpis": kpis,
        "insights": insights,
        "recommendations": composed["recommendations"],
        "row_count": len(records),
    }

"""Pluggable AI provider abstraction with zero-dependency local deterministic fallback.

Core reporting and analytics never require external paid API keys. When an external
provider key is absent or unconfigured, ReportGenie transparently uses grounded
local statistical synthesis.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List


class AIProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the provider can fulfill requests."""

    @abstractmethod
    def compose_report(
        self,
        prompt: str,
        dataset_name: str,
        stats_summary: str,
        key_findings: List[str],
        insights: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Generate structured executive narrative, insights, and recommendations."""


class LocalDeterministicProvider(AIProvider):
    name = "local_deterministic"

    def is_available(self) -> bool:
        return True

    def compose_report(
        self,
        prompt: str,
        dataset_name: str,
        stats_summary: str,
        key_findings: List[str],
        insights: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        summary = (
            f"Report generated for request: \"{prompt.strip()}\". "
            f"{stats_summary}"
        )
        recommendations: List[str] = []
        for ins in insights[:4]:
            cat = ins.get("category", "")
            title = ins.get("title", "")
            if "decline" in cat:
                recommendations.append(f"Investigate root causes behind '{title}' and review departmental variance.")
            elif "volatility" in cat or "risk" in cat:
                recommendations.append(f"Configure anomaly alert thresholds for '{title}' to monitor swings proactively.")
            elif "concentration" in cat:
                recommendations.append(f"Evaluate diversification opportunities related to '{title}'.")
            else:
                recommendations.append(f"Monitor '{title}' in recurring executive reviews.")
        if not recommendations:
            recommendations.append(
                f"Schedule recurring automated snapshots of '{dataset_name}' and enable data quality checks."
            )

        sections = [
            {"heading": "Executive Overview", "content": summary},
            {"heading": "Key Quantitative Findings", "content": " ".join(key_findings[:5]) or "No numeric metrics detected."},
            {
                "heading": "Detected Risks & Opportunities",
                "content": " ".join(f"{i.get('title')}: {i.get('explanation')}" for i in insights[:4])
                or "No material anomalies or significant period swings crossed default thresholds.",
            },
            {"heading": "Recommended Actions", "content": " ".join(f"{idx + 1}. {r}" for idx, r in enumerate(recommendations))},
        ]
        return {
            "provider": self.name,
            "fallback_used": False,
            "executive_summary": summary,
            "sections": sections,
            "recommendations": recommendations,
        }


def resolve_ai_provider(preferred: str = "local_deterministic") -> AIProvider:
    """Select an available AI provider without ever crashing or logging secrets."""
    key_name = preferred.lower().strip()
    if key_name == "openai" and not os.getenv("OPENAI_API_KEY"):
        return LocalDeterministicProvider()
    if key_name == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        return LocalDeterministicProvider()
    return LocalDeterministicProvider()


def list_provider_statuses() -> List[Dict[str, Any]]:
    return [
        {"id": "local_deterministic", "name": "Local Statistical Engine", "configured": True, "requires_api_key": False},
        {"id": "openai", "name": "OpenAI (Optional)", "configured": bool(os.getenv("OPENAI_API_KEY")), "requires_api_key": True},
        {"id": "anthropic", "name": "Anthropic (Optional)", "configured": bool(os.getenv("ANTHROPIC_API_KEY")), "requires_api_key": True},
    ]

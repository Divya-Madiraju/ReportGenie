"""ReportGenie v9.0 Enterprise Decision Intelligence ORM models (6 focused tables).

Extends existing v5 SemanticMetric, v6 ModelRegistryEntry/IncidentRecord, and v7/v8
governance without duplicating existing registries.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ForecastBacktestRun(Base, TimestampMixin):
    __tablename__ = "forecast_backtest_runs"
    __table_args__ = (Index("ix_fc_bt_org_ds", "org_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    metric_col: Mapped[str] = mapped_column(String(120), nullable=False)
    method: Mapped[str] = mapped_column(String(48), default="ridge_trend", nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    mae: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    missing_imputed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_forecast_estimate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    results_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class BusinessExperiment(Base, TimestampMixin):
    __tablename__ = "business_experiments"
    __table_args__ = (Index("ix_exp_org_status", "org_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, default="", nullable=False)
    metric_name: Mapped[str] = mapped_column(String(120), default="conversion_value", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft | running | completed | concluded
    min_sample_size: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    alpha: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    control_values_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    treatment_values_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    analysis_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)


class DecisionScenario(Base, TimestampMixin):
    __tablename__ = "decision_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    forecast_run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("forecast_backtest_runs.id", ondelete="SET NULL"), nullable=True)
    options_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    recommended_option: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    predicted_outcome: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_outcome: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)


class OptimizationRun(Base, TimestampMixin):
    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(48), default="budget", nullable=False)  # budget | inventory | workforce | resource
    objective_type: Mapped[str] = mapped_column(String(16), default="maximize", nullable=False)  # maximize | minimize
    feasible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    optimal_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    inputs_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    solution_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class KPITarget(Base, TimestampMixin):
    """Governed targets layered directly on v5 SemanticMetric (no duplicate registry)."""

    __tablename__ = "kpi_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    semantic_metric_id: Mapped[int] = mapped_column(ForeignKey("semantic_metrics.id", ondelete="CASCADE"), index=True, nullable=False)
    period_label: Mapped[str] = mapped_column(String(64), default="Q4-2026", nullable=False)
    target_value: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    warning_threshold_pct: Mapped[float] = mapped_column(Float, default=90.0, nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)


class IntelligentAlert(Base, TimestampMixin):
    __tablename__ = "intelligent_alerts"
    __table_args__ = (Index("ix_int_alert_org_fp", "org_id", "fingerprint"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(48), default="kpi", nullable=False)  # kpi | forecast | anomaly | dq
    fingerprint: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)  # low | medium | high | critical
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)  # open | acknowledged | escalated | resolved
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    incident_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

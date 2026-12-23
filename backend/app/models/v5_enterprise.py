"""ReportGenie v5.0 Enterprise ORM models.

Adds Autonomous AI Agent runs, Semantic Metrics & Models, Streaming channels/events/DLQ,
scoped hashed API Tokens, Data Quality Remediation Proposals (human-approved),
AI Dashboard Recommendations, and K-Means Segmentation runs.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class AIAgentRun(Base, TimestampMixin):
    __tablename__ = "ai_agent_runs"
    __table_args__ = (Index("ix_agent_runs_org_status", "org_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    agent_type: Mapped[str] = mapped_column(String(64), nullable=False)  # dataset_analyst | report_builder | dashboard_advisor
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)  # completed | awaiting_approval | cancelled | failed
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    max_steps: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    steps_trace_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    output_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class SemanticMetric(Base, TimestampMixin):
    __tablename__ = "semantic_metrics"
    __table_args__ = (UniqueConstraint("org_id", "name", "version", name="uq_sem_metric_org_name_ver"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    display_name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expression: Mapped[str] = mapped_column(String(255), nullable=False)  # e.g. SUM(revenue) or AVG(profit)
    dimension_col: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    unit: Mapped[str] = mapped_column(String(32), default="number", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    allowed_roles_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    certified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class SemanticModel(Base, TimestampMixin):
    __tablename__ = "semantic_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    domain: Mapped[str] = mapped_column(String(80), default="analytics", nullable=False)
    datasets_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    relationships_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    glossary_map_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class StreamChannel(Base, TimestampMixin):
    __tablename__ = "stream_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(100), default="amount", nullable=False)
    window_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    max_buffer_events: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    retention_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class StreamEvent(Base, TimestampMixin):
    __tablename__ = "stream_events"
    __table_args__ = (Index("ix_stream_evt_chan_created", "channel_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    channel_id: Mapped[int] = mapped_column(ForeignKey("stream_channels.id", ondelete="CASCADE"), nullable=False)
    event_key: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class StreamDeadLetter(Base, TimestampMixin):
    __tablename__ = "stream_dead_letters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    channel_id: Mapped[int] = mapped_column(ForeignKey("stream_channels.id", ondelete="CASCADE"), index=True, nullable=False)
    raw_payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    replayed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ApiToken(Base, TimestampMixin):
    """Scoped API access token storing only SHA-256 hash and safe prefix."""

    __tablename__ = "api_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(24), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    scopes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class RemediationProposal(Base, TimestampMixin):
    """Human-approved data quality remediation plan; never silently mutates production data."""

    __tablename__ = "remediation_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    issue_type: Mapped[str] = mapped_column(String(64), nullable=False)  # missing_values | duplicates | schema_drift | outliers
    column_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    affected_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposed_action: Mapped[str] = mapped_column(Text, nullable=False)
    etl_step_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | approved | rejected
    reviewed_by_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class DashboardRecommendation(Base, TimestampMixin):
    __tablename__ = "dashboard_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    widgets_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class SegmentationRun(Base, TimestampMixin):
    __tablename__ = "segmentation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    features_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    n_clusters: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    silhouette_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    clusters_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

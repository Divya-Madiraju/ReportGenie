"""ReportGenie v4.0 Enterprise ORM models.

Adds AI Report Studio drafts, NL-to-SQL history, dashboard versioning/snapshots,
collaborative presence sessions, anomaly alert rules/events, append-only data
access logs, compliance export history, and workspace configuration records.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class AIReportDraft(Base, TimestampMixin):
    __tablename__ = "ai_report_drafts"
    __table_args__ = (Index("ix_ai_report_drafts_org_ds", "org_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="local_deterministic", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sections_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    kpis_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    insights_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    recommendations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    history_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class NLSQLQueryHistory(Base, TimestampMixin):
    __tablename__ = "nl_sql_query_history"
    __table_args__ = (Index("ix_nl_sql_hist_org_created", "org_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    generated_sql: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="executed", nullable=False)  # executed | blocked | error
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)


class DashboardVersion(Base, TimestampMixin):
    __tablename__ = "dashboard_versions"
    __table_args__ = (Index("ix_dash_ver_dash_num", "dashboard_id", "version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dashboard_id: Mapped[int] = mapped_column(ForeignKey("dashboards.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(160), default="Saved version", nullable=False)
    widgets_snapshot_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    filters_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class DashboardSnapshot(Base, TimestampMixin):
    __tablename__ = "dashboard_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dashboard_id: Mapped[int] = mapped_column(ForeignKey("dashboards.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class UserPresenceSession(Base, TimestampMixin):
    __tablename__ = "user_presence_sessions"
    __table_args__ = (Index("ix_presence_org_res", "org_id", "resource_type", "resource_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_email: Mapped[str] = mapped_column(String(255), nullable=False)
    user_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)  # report | dashboard
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    active_section: Mapped[str] = mapped_column(String(120), default="overview", nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AnomalyAlertRule(Base, TimestampMixin):
    __tablename__ = "anomaly_alert_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    metric_column: Mapped[str] = mapped_column(String(120), nullable=False)
    method: Mapped[str] = mapped_column(String(48), default="zscore", nullable=False)
    threshold_score: Mapped[float] = mapped_column(Float, default=2.2, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="high", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_evaluated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AnomalyAlertEvent(Base, TimestampMixin):
    __tablename__ = "anomaly_alert_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    rule_id: Mapped[int] = mapped_column(ForeignKey("anomaly_alert_rules.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(Integer, nullable=False)
    anomaly_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class DataAccessEvent(Base, TimestampMixin):
    """Append-only application-level data access record for compliance visibility."""

    __tablename__ = "data_access_events"
    __table_args__ = (Index("ix_data_access_org_res", "org_id", "resource_type", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_email: Mapped[str] = mapped_column(String(255), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)  # dataset | report | nl_sql | export
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False)
    operation: Mapped[str] = mapped_column(String(48), default="read", nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    classification: Mapped[str] = mapped_column(String(40), default="internal", nullable=False)


class ComplianceExportLog(Base, TimestampMixin):
    __tablename__ = "compliance_export_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    requested_by_email: Mapped[str] = mapped_column(String(255), nullable=False)
    export_format: Mapped[str] = mapped_column(String(24), default="json", nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    filter_summary: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)


class WorkspaceConfig(Base, TimestampMixin):
    __tablename__ = "workspace_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(64), default="local_deterministic", nullable=False)
    sql_row_limit: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    sql_timeout_seconds: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    default_timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    settings_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

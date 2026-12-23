"""ReportGenie v3.0 Enterprise ORM models: Formulas, Visual Joins, Distributed Jobs,
Lineage Snapshots, Multi-Tenancy Quotas & Subscriptions, Performance Benchmarks,
Backups, Connector Certification, and Collaborative Edit Locks.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class SavedFormula(Base, TimestampMixin):
    __tablename__ = "saved_formulas"
    __table_args__ = (UniqueConstraint("org_id", "name", name="uq_formula_org_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    expression: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    return_type: Mapped[str] = mapped_column(String(32), default="float", nullable=False)
    dependencies_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class SavedJoinConfig(Base, TimestampMixin):
    __tablename__ = "saved_join_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    base_dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    joins_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    last_row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class BackgroundJob(Base, TimestampMixin):
    __tablename__ = "background_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    job_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=5, index=True, nullable=False)  # 1=highest, 10=lowest
    depends_on_job_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    checkpoint_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    worker_id: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class JobWorkerHeartbeat(Base, TimestampMixin):
    __tablename__ = "job_worker_heartbeats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    worker_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="online", nullable=False)
    jobs_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class LineageSnapshot(Base, TimestampMixin):
    __tablename__ = "lineage_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    node_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    edge_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    graph_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class TenantQuota(Base, TimestampMixin):
    __tablename__ = "tenant_quotas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False)
    max_users: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    max_datasets: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    max_reports: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    max_rows_per_dataset: Mapped[int] = mapped_column(Integer, default=250000, nullable=False)
    max_storage_mb: Mapped[int] = mapped_column(Integer, default=5120, nullable=False)
    max_concurrent_jobs: Mapped[int] = mapped_column(Integer, default=8, nullable=False)


class TenantSubscription(Base, TimestampMixin):
    __tablename__ = "tenant_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False)
    plan_tier: Mapped[str] = mapped_column(String(40), default="enterprise", nullable=False)  # starter | growth | enterprise
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(24), default="annual", nullable=False)
    features_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class PerformanceBenchmark(Base, TimestampMixin):
    __tablename__ = "performance_benchmarks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    benchmark_name: Mapped[str] = mapped_column(String(120), nullable=False)
    rows_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rows_per_second: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cache_hit_rate_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class ConnectorCertification(Base, TimestampMixin):
    __tablename__ = "connector_certifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    checks_passed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checks_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    report_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class BackupRecord(Base, TimestampMixin):
    __tablename__ = "backup_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    backup_name: Mapped[str] = mapped_column(String(160), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    table_counts_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)


class ReportDraftLock(Base, TimestampMixin):
    __tablename__ = "report_draft_locks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    report_id: Mapped[int] = mapped_column(ForeignKey("report_definitions.id", ondelete="CASCADE"), unique=True, nullable=False)
    locked_by_email: Mapped[str] = mapped_column(String(255), nullable=False)
    base_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CollaborationActivity(Base, TimestampMixin):
    __tablename__ = "collaboration_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)

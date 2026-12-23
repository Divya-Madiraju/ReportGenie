"""ReportGenie v8.0 Enterprise ORM models (12 new tables; 123 total ORM models).

Extends v1–v7 without duplicating existing registries:
- DataContract: versioned schema/SLA/business-rule contracts with approval workflow
- DataQualitySnapshot: historical DQ profiles & trend tracking
- ProcessEventLog & ProcessModelDefinition: deterministic process mining & conformance
- SensitiveColumnTag & PrivacyPolicyRule: privacy metadata, cohort size & DP parameters
- ModelRiskCard: governance card extending existing ModelRegistryEntry (no 2nd registry)
- ResilienceConfig & RecoveryRunbookDrill: RPO/RTO config & DR runbooks/drills
- DeveloperIntegration, WebhookEndpoint & WebhookDeliveryLog: integration governance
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


class DataContract(Base, TimestampMixin):
    __tablename__ = "data_contracts"
    __table_args__ = (Index("ix_contracts_org_ds_ver", "org_id", "dataset_id", "version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft | pending_approval | published | deprecated
    has_breaking_change: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    breaking_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    schema_rules_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [{column, type, nullable, unique}]
    business_rules_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [{column, rule, value}]
    sla_freshness_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    change_note: Mapped[str] = mapped_column(Text, default="", nullable=False)


class DataQualitySnapshot(Base, TimestampMixin):
    __tablename__ = "data_quality_snapshots"
    __table_args__ = (Index("ix_dq_snap_org_ds", "org_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    completeness: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    uniqueness: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    validity: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    consistency: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    freshness: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    anomaly_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    threshold_score: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class ProcessEventLog(Base, TimestampMixin):
    __tablename__ = "process_event_logs"
    __table_args__ = (Index("ix_proc_evt_org_proc", "org_id", "process_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    process_name: Mapped[str] = mapped_column(String(160), nullable=False)
    case_id: Mapped[str] = mapped_column(String(120), nullable=False)
    activity: Mapped[str] = mapped_column(String(160), nullable=False)
    event_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resource: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    attributes_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class ProcessModelDefinition(Base, TimestampMixin):
    __tablename__ = "process_model_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    process_name: Mapped[str] = mapped_column(String(160), nullable=False)
    expected_sequence_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    allowed_transitions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)


class SensitiveColumnTag(Base, TimestampMixin):
    __tablename__ = "sensitive_column_tags"
    __table_args__ = (Index("ix_sens_col_org_ds", "org_id", "dataset_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    column_name: Mapped[str] = mapped_column(String(120), nullable=False)
    classification: Mapped[str] = mapped_column(String(48), default="pii", nullable=False)  # pii | financial | health | confidential | public
    mask_strategy: Mapped[str] = mapped_column(String(32), default="partial", nullable=False)  # partial | redact | hash | email
    tagged_by: Mapped[str] = mapped_column(String(255), nullable=False)


class PrivacyPolicyRule(Base, TimestampMixin):
    __tablename__ = "privacy_policy_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    min_cohort_size: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    dp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dp_epsilon: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    dp_sensitivity: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class ModelRiskCard(Base, TimestampMixin):
    """Governance card attached to existing v6 ModelRegistryEntry (single source of truth)."""

    __tablename__ = "model_risk_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    registry_id: Mapped[int] = mapped_column(ForeignKey("model_registry_entries.id", ondelete="CASCADE"), index=True, nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    intended_use: Mapped[str] = mapped_column(Text, default="", nullable=False)
    limitations: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)  # low | medium | high | critical
    approval_status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)  # pending_review | approved | rejected
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fairness_metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    review_history_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class ResilienceConfig(Base, TimestampMixin):
    __tablename__ = "resilience_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    rpo_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    rto_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    backup_schedule_cron: Mapped[str] = mapped_column(String(64), default="0 2 * * *", nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class RecoveryRunbookDrill(Base, TimestampMixin):
    __tablename__ = "recovery_runbook_drills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    runbook_steps_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    drill_type: Mapped[str] = mapped_column(String(48), default="simulated_readiness_check", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    backup_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="passed", nullable=False)  # passed | warning | failed
    estimated_rto_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    executed_by: Mapped[str] = mapped_column(String(255), nullable=False)


class DeveloperIntegration(Base, TimestampMixin):
    __tablename__ = "developer_integrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    api_version: Mapped[str] = mapped_column(String(24), default="v1", nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)  # active | deprecated | disabled
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    scopes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)


class WebhookEndpoint(Base, TimestampMixin):
    __tablename__ = "webhook_endpoints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    integration_id: Mapped[Optional[int]] = mapped_column(ForeignKey("developer_integrations.id", ondelete="SET NULL"), nullable=True)
    url: Mapped[str] = mapped_column(String(400), nullable=False)
    events_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    secret_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class WebhookDeliveryLog(Base, TimestampMixin):
    __tablename__ = "webhook_delivery_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    webhook_id: Mapped[int] = mapped_column(ForeignKey("webhook_endpoints.id", ondelete="CASCADE"), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    signature_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="simulated_delivered", nullable=False)  # simulated_delivered | failed | verified
    payload_preview_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

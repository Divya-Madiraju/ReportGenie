"""ReportGenie v6.0 Enterprise ORM models (bringing total to 101 ORM models).

Covers Lakehouse medallion layers (bronze/silver/gold), AI Business Copilot threads,
Financial Intelligence snapshots, Federated query provenance, MLOps Model Registry &
Experiments, Incident Management, Document Intelligence, and Command Center preferences.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class LakehouseLayerTable(Base, TimestampMixin):
    __tablename__ = "lakehouse_layer_tables"
    __table_args__ = (Index("ix_lakehouse_org_layer", "org_id", "layer"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    layer: Mapped[str] = mapped_column(String(24), default="bronze", nullable=False)  # bronze | silver | gold
    partition_key: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    schema_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    storage_uri: Mapped[str] = mapped_column(String(400), default="local://lakehouse", nullable=False)
    promoted_from_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class CopilotConversation(Base, TimestampMixin):
    __tablename__ = "copilot_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)


class CopilotMessage(Base, TimestampMixin):
    __tablename__ = "copilot_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("copilot_conversations.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class FinancialSnapshot(Base, TimestampMixin):
    __tablename__ = "financial_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    total_revenue: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_expense: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_profit: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    margin_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class FederatedQueryLog(Base, TimestampMixin):
    __tablename__ = "federated_query_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    user_email: Mapped[str] = mapped_column(String(255), nullable=False)
    dataset_ids_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    metric_col: Mapped[str] = mapped_column(String(120), nullable=False)
    total_rows_scanned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    authorized_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    denied_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ModelRegistryEntry(Base, TimestampMixin):
    __tablename__ = "model_registry_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    task_type: Mapped[str] = mapped_column(String(48), default="forecasting", nullable=False)
    active_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    previous_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stage: Mapped[str] = mapped_column(String(32), default="staging", nullable=False)  # staging | production | archived
    drift_status: Mapped[str] = mapped_column(String(32), default="healthy", nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class ModelExperimentRun(Base, TimestampMixin):
    __tablename__ = "model_experiment_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    registry_id: Mapped[int] = mapped_column(ForeignKey("model_registry_entries.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    params_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class IncidentRecord(Base, TimestampMixin):
    __tablename__ = "incident_records"
    __table_args__ = (Index("ix_incidents_org_status", "org_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)  # low | medium | high | critical
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)  # open | acknowledged | escalated | resolved
    assigned_to_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="manual", nullable=False)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolution_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class IngestedDocument(Base, TimestampMixin):
    __tablename__ = "ingested_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(48), default="report", nullable=False)  # financial | contract | report | spreadsheet | memo
    filename: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracted_tables_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    mapped_dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class CommandCenterPreference(Base, TimestampMixin):
    __tablename__ = "command_center_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    role_view: Mapped[str] = mapped_column(String(48), default="executive", nullable=False)
    pinned_modules_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

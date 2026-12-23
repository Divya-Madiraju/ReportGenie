"""ReportGenie v2.0 Enterprise ORM models: Data Warehouse, DAG Orchestration,
Data Catalog & Lineage, Collaboration, Advanced Security/Governance, Marketplace, and Monitoring.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


# ---------------------------------------------------------------------------
# A. Enterprise Data Warehouse (Star / Snowflake / SCD2 / Data Marts)
# ---------------------------------------------------------------------------
class WarehouseSchema(Base, TimestampMixin):
    __tablename__ = "warehouse_schemas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    schema_type: Mapped[str] = mapped_column(String(40), default="star", nullable=False)  # star | snowflake
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    refresh_cron: Mapped[str] = mapped_column(String(100), default="0 2 * * *", nullable=False)
    last_refreshed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    dimensions: Mapped[list["DimensionTable"]] = relationship(back_populates="warehouse", cascade="all, delete-orphan")
    facts: Mapped[list["FactTable"]] = relationship(back_populates="warehouse", cascade="all, delete-orphan")


class DimensionTable(Base, TimestampMixin):
    __tablename__ = "dimension_tables"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouse_schemas.id", ondelete="CASCADE"), index=True, nullable=False)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    source_dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    natural_key: Mapped[str] = mapped_column(String(120), nullable=False)
    attributes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    scd_type: Mapped[int] = mapped_column(Integer, default=2, nullable=False)  # 1 or 2
    parent_dimension_id: Mapped[Optional[int]] = mapped_column(ForeignKey("dimension_tables.id", ondelete="SET NULL"), nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    warehouse: Mapped["WarehouseSchema"] = relationship(back_populates="dimensions")


class FactTable(Base, TimestampMixin):
    __tablename__ = "fact_tables"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouse_schemas.id", ondelete="CASCADE"), index=True, nullable=False)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    source_dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    grain_description: Mapped[str] = mapped_column(String(250), default="", nullable=False)
    measures_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    dimension_keys_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    index_hints_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    warehouse: Mapped["WarehouseSchema"] = relationship(back_populates="facts")


class SCDHistoryRecord(Base, TimestampMixin):
    __tablename__ = "scd_history_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dimension_id: Mapped[int] = mapped_column(ForeignKey("dimension_tables.id", ondelete="CASCADE"), index=True, nullable=False)
    natural_key_value: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    attributes_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)


class DataMart(Base, TimestampMixin):
    __tablename__ = "data_marts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouse_schemas.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(80), default="finance", nullable=False)
    query_spec_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    materialized_rows_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_materialized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class WarehouseLoadLog(Base, TimestampMixin):
    __tablename__ = "warehouse_load_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouse_schemas.id", ondelete="CASCADE"), index=True, nullable=False)
    target_name: Mapped[str] = mapped_column(String(160), nullable=False)
    load_mode: Mapped[str] = mapped_column(String(32), default="incremental", nullable=False)
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)


# ---------------------------------------------------------------------------
# B. Advanced ETL & DAG Pipeline Orchestration
# ---------------------------------------------------------------------------
class PipelineDAG(Base, TimestampMixin):
    __tablename__ = "pipeline_dags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_parallelism: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    schedule_cron: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_status: Mapped[str] = mapped_column(String(40), default="idle", nullable=False)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    nodes: Mapped[list["PipelineNode"]] = relationship(back_populates="dag", cascade="all, delete-orphan")
    edges: Mapped[list["PipelineEdge"]] = relationship(back_populates="dag", cascade="all, delete-orphan")


class PipelineNode(Base, TimestampMixin):
    __tablename__ = "pipeline_nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dag_id: Mapped[int] = mapped_column(ForeignKey("pipeline_dags.id", ondelete="CASCADE"), index=True, nullable=False)
    node_key: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    node_type: Mapped[str] = mapped_column(String(48), nullable=False)  # source | transform | quality | warehouse | report | condition
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    pos_x: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pos_y: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    dag: Mapped["PipelineDAG"] = relationship(back_populates="nodes")


class PipelineEdge(Base):
    __tablename__ = "pipeline_edges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dag_id: Mapped[int] = mapped_column(ForeignKey("pipeline_dags.id", ondelete="CASCADE"), index=True, nullable=False)
    source_key: Mapped[str] = mapped_column(String(80), nullable=False)
    target_key: Mapped[str] = mapped_column(String(80), nullable=False)
    condition_expr: Mapped[str] = mapped_column(String(120), default="always", nullable=False)

    dag: Mapped["PipelineDAG"] = relationship(back_populates="edges")


class PipelineRun(Base, TimestampMixin):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dag_id: Mapped[int] = mapped_column(ForeignKey("pipeline_dags.id", ondelete="CASCADE"), index=True, nullable=False)
    dag_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="running", nullable=False)
    checkpoint_node: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=False) if False else mapped_column(DateTime(timezone=True), nullable=True)


class PipelineNodeRun(Base, TimestampMixin):
    __tablename__ = "pipeline_node_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True, nullable=False)
    node_key: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rows_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)


# ---------------------------------------------------------------------------
# C. Enterprise Data Catalog, Lineage & Business Glossary
# ---------------------------------------------------------------------------
class CatalogEntry(Base, TimestampMixin):
    __tablename__ = "catalog_entries"
    __table_args__ = (UniqueConstraint("org_id", "dataset_id", name="uq_catalog_org_ds"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    domain: Mapped[str] = mapped_column(String(80), default="analytics", index=True, nullable=False)
    classification: Mapped[str] = mapped_column(String(40), default="internal", nullable=False)  # public | internal | confidential | restricted
    sensitivity_tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    glossary_terms_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    certified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class LineageEdge(Base, TimestampMixin):
    __tablename__ = "lineage_edges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    upstream_type: Mapped[str] = mapped_column(String(40), nullable=False)  # datasource | dataset | pipeline | warehouse | report
    upstream_id: Mapped[str] = mapped_column(String(80), nullable=False)
    upstream_column: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    downstream_type: Mapped[str] = mapped_column(String(40), nullable=False)
    downstream_id: Mapped[str] = mapped_column(String(80), nullable=False)
    downstream_column: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    transformation: Mapped[str] = mapped_column(String(200), default="", nullable=False)


class GlossaryTerm(Base, TimestampMixin):
    __tablename__ = "glossary_terms"
    __table_args__ = (UniqueConstraint("org_id", "term", name="uq_glossary_org_term"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    term: Mapped[str] = mapped_column(String(150), nullable=False)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(80), default="general", nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    synonyms_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


# ---------------------------------------------------------------------------
# D. Report Collaboration
# ---------------------------------------------------------------------------
class ReportComment(Base, TimestampMixin):
    __tablename__ = "report_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    report_id: Mapped[int] = mapped_column(ForeignKey("report_definitions.id", ondelete="CASCADE"), index=True, nullable=False)
    author_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_email: Mapped[str] = mapped_column(String(255), nullable=False)
    section_ref: Mapped[str] = mapped_column(String(120), default="general", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ReportSubscription(Base, TimestampMixin):
    __tablename__ = "report_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    report_id: Mapped[int] = mapped_column(ForeignKey("report_definitions.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    frequency: Mapped[str] = mapped_column(String(32), default="weekly", nullable=False)
    channel: Mapped[str] = mapped_column(String(32), default="in_app", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ReportShareLink(Base, TimestampMixin):
    __tablename__ = "report_share_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    report_id: Mapped[int] = mapped_column(ForeignKey("report_definitions.id", ondelete="CASCADE"), index=True, nullable=False)
    share_token: Mapped[str] = mapped_column(String(96), unique=True, index=True, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    allowed_roles_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    access_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


# ---------------------------------------------------------------------------
# E. Advanced Security, RLS, Column Masking, Retention & Access Reviews
# ---------------------------------------------------------------------------
class RowLevelPolicy(Base, TimestampMixin):
    __tablename__ = "row_level_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    column_name: Mapped[str] = mapped_column(String(120), nullable=False)
    operator: Mapped[str] = mapped_column(String(24), default="eq", nullable=False)
    filter_value: Mapped[str] = mapped_column(String(255), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ColumnPermission(Base, TimestampMixin):
    __tablename__ = "column_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    column_name: Mapped[str] = mapped_column(String(120), nullable=False)
    access_mode: Mapped[str] = mapped_column(String(32), default="mask", nullable=False)  # allow | mask | deny
    mask_strategy: Mapped[str] = mapped_column(String(32), default="partial", nullable=False)  # partial | hash | redact | email


class DataRetentionRule(Base, TimestampMixin):
    __tablename__ = "data_retention_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)  # generated_reports | audit_logs | dataset_versions
    retain_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False)
    action: Mapped[str] = mapped_column(String(32), default="archive", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AccessReviewRequest(Base, TimestampMixin):
    __tablename__ = "access_review_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    subject_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reviewer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    scope: Mapped[str] = mapped_column(String(160), default="workspace_access", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | certified | revoked
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# F. Integration Marketplace & Monitoring Telemetry
# ---------------------------------------------------------------------------
class MarketplaceConnector(Base, TimestampMixin):
    __tablename__ = "marketplace_connectors"
    __table_args__ = (UniqueConstraint("slug", name="uq_marketplace_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(24), default="1.0.0", nullable=False)
    provider: Mapped[str] = mapped_column(String(120), default="ReportGenie Community", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_installed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    health_status: Mapped[str] = mapped_column(String(32), default="available", nullable=False)
    config_schema_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class MetricEvent(Base, TimestampMixin):
    __tablename__ = "metric_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(Integer, default=0, index=True, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    tags_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

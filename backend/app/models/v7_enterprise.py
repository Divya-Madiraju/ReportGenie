"""ReportGenie v7.0 Enterprise ORM models (bringing total to 111 ORM models).

Covers Autonomous AI Research Agents, Enterprise Knowledge Graph & RAG, Causal &
Prescriptive Analytics, Digital Twin Simulations, Data Marketplace listings & access
requests, Zero-Trust Session Risk, AI Business Process Automation blueprints, and
Multi-Organization Data-Sharing Agreements.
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


class ResearchAgentRun(Base, TimestampMixin):
    __tablename__ = "research_agent_runs"
    __table_args__ = (Index("ix_research_runs_org_status", "org_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    topic: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | awaiting_approval | completed | failed | recovered
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    plan_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    citations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    report_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checkpoint_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)


class KnowledgeDocument(Base, TimestampMixin):
    __tablename__ = "knowledge_documents"
    __table_args__ = (Index("ix_knowledge_docs_org_vis", "org_id", "visibility"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    owner_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(240), default="manual", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="org", nullable=False)  # org | restricted | private
    allowed_roles_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class KnowledgeEntity(Base, TimestampMixin):
    __tablename__ = "knowledge_entities"
    __table_args__ = (Index("ix_knowledge_ent_org_doc", "org_id", "document_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False)
    entity_name: Mapped[str] = mapped_column(String(160), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), default="concept", nullable=False)
    related_to: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    relation_type: Mapped[str] = mapped_column(String(64), default="mentions", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)


class CausalAnalysisRun(Base, TimestampMixin):
    __tablename__ = "causal_analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    treatment_col: Mapped[str] = mapped_column(String(120), nullable=False)
    outcome_col: Mapped[str] = mapped_column(String(120), nullable=False)
    correlation: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_slope: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    r_squared: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(40), default="observational_correlation", nullable=False)
    caveat: Mapped[str] = mapped_column(Text, default="", nullable=False)
    results_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class SimulationRun(Base, TimestampMixin):
    __tablename__ = "simulation_runs"
    __table_args__ = (Index("ix_sim_runs_org_domain", "org_id", "domain"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(48), default="financial", nullable=False)  # financial | demand | operational | resource
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_simulated_estimate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    iterations: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class DataMarketplaceListing(Base, TimestampMixin):
    __tablename__ = "data_marketplace_listings"
    __table_args__ = (Index("ix_dmkt_org_vis", "org_id", "visibility"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="general", nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="public_org", nullable=False)  # public_org | restricted | private
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rating_avg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rating_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class DataAccessRequest(Base, TimestampMixin):
    __tablename__ = "data_access_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    listing_id: Mapped[int] = mapped_column(ForeignKey("data_marketplace_listings.id", ondelete="CASCADE"), index=True, nullable=False)
    requester_email: Mapped[str] = mapped_column(String(255), nullable=False)
    justification: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | approved | rejected
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ZeroTrustSessionRisk(Base, TimestampMixin):
    __tablename__ = "zero_trust_session_risks"
    __table_args__ = (Index("ix_zt_risk_org_level", "org_id", "risk_level"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_email: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(120), default="api_access", nullable=False)
    resource: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(24), default="low", nullable=False)  # low | medium | high | critical
    decision: Mapped[str] = mapped_column(String(24), default="allow", nullable=False)  # allow | challenge | deny
    signals_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class AIWorkflowBlueprint(Base, TimestampMixin):
    __tablename__ = "ai_workflow_blueprints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    template_type: Mapped[str] = mapped_column(String(64), default="custom", nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(48), default="manual", nullable=False)  # manual | schedule | anomaly | quality_drop
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft | pending_approval | active | paused
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    steps_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    run_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_status: Mapped[str] = mapped_column(String(32), default="never_run", nullable=False)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class OrgDataSharingAgreement(Base, TimestampMixin):
    __tablename__ = "org_data_sharing_agreements"
    __table_args__ = (Index("ix_org_share_src_tgt", "source_org_id", "target_org_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    target_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(120), nullable=False)
    aggregation_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_row_k_anonymity: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)  # pending | active | revoked
    approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

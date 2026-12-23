"""Extensible Integration Marketplace API covering DB, NoSQL, Cloud, CRM, ERP, Marketing, and Finance."""

from __future__ import annotations

from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import MarketplaceConnector, User

router = APIRouter(prefix="/marketplace", tags=["Integration Marketplace"])

DEFAULT_MARKETPLACE = [
    ("snowflake-dw", "Snowflake Data Cloud", "database", "2.1.0", "ReportGenie Official", "Cloud warehouse sync with incremental watermark extraction."),
    ("bigquery-gcp", "Google BigQuery", "database", "1.8.0", "ReportGenie Official", "Serverless analytical SQL warehouse adapter."),
    ("salesforce-crm", "Salesforce CRM", "crm", "2.0.0", "ReportGenie Partners", "Sync Accounts, Opportunities, Leads, and pipeline stages."),
    ("hubspot-crm", "HubSpot Marketing & CRM", "marketing", "1.6.0", "ReportGenie Partners", "Ingest contacts, deals, campaign attribution, and engagement."),
    ("sap-erp", "SAP S/4HANA ERP", "erp", "1.4.0", "Enterprise Connectors", "Financial ledger, cost center, and procurement reporting adapter."),
    ("netsuite-erp", "Oracle NetSuite", "erp", "1.5.0", "Enterprise Connectors", "Automated GL transactions, AR/AP aging, and revenue schedules."),
    ("stripe-billing", "Stripe Financial API", "financial", "2.2.0", "ReportGenie Official", "Subscriptions, invoices, payouts, MRR, and churn telemetry."),
    ("quickbooks-fin", "QuickBooks Online", "financial", "1.3.0", "ReportGenie Community", "P&L, balance sheet, and expense account extraction."),
    ("google-ads", "Google Ads Analytics", "marketing", "1.7.0", "ReportGenie Community", "Campaign spend, impressions, clicks, and conversion ROI."),
    ("aws-s3-lake", "Amazon S3 Data Lake", "cloud", "2.0.0", "ReportGenie Official", "Parquet, CSV, and JSON object ingestion from S3 buckets."),
    ("azure-blob", "Azure Blob Storage", "cloud", "1.4.0", "ReportGenie Official", "Scheduled container sync for enterprise reporting drops."),
    ("zendesk-support", "Zendesk Support Ops", "business_app", "1.2.0", "ReportGenie Community", "Ticket SLA, CSAT, backlog, and agent efficiency analytics."),
]


def _ensure_seeded(db: Session) -> None:
    if db.query(MarketplaceConnector).count() > 0:
        return
    for slug, name, cat, ver, prov, desc in DEFAULT_MARKETPLACE:
        db.add(MarketplaceConnector(slug=slug, name=name, category=cat, version=ver, provider=prov, description=desc, is_installed=slug in {"stripe-billing", "aws-s3-lake"}, health_status="healthy" if slug in {"stripe-billing", "aws-s3-lake"} else "available"))
    db.commit()


class CustomConnectorIn(BaseModel):
    slug: str
    name: str
    category: str = "business_app"
    version: str = "1.0.0"
    provider: str = "Custom SDK"
    description: str = ""
    config_schema: Dict = {}


@router.get("/connectors")
def list_marketplace(category: str | None = None, current_user: User = Depends(require_permission("datasources:read")), db: Session = Depends(get_db)):
    _ensure_seeded(db)
    q = db.query(MarketplaceConnector)
    if category:
        q = q.filter(MarketplaceConnector.category == category)
    return [
        {"id": c.id, "slug": c.slug, "name": c.name, "category": c.category, "version": c.version, "provider": c.provider, "description": c.description, "is_installed": c.is_installed, "health_status": c.health_status}
        for c in q.order_by(MarketplaceConnector.is_installed.desc(), MarketplaceConnector.name.asc()).all()
    ]


@router.post("/connectors", status_code=status.HTTP_201_CREATED)
def register_connector(payload: CustomConnectorIn, current_user: User = Depends(require_permission("datasources:write")), db: Session = Depends(get_db)):
    _ensure_seeded(db)
    if db.query(MarketplaceConnector).filter(MarketplaceConnector.slug == payload.slug).first():
        raise HTTPException(status_code=409, detail="Connector slug already registered.")
    c = MarketplaceConnector(slug=payload.slug, name=payload.name, category=payload.category, version=payload.version, provider=payload.provider, description=payload.description, config_schema_json=payload.config_schema, is_installed=True, health_status="healthy")
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "slug": c.slug}


@router.post("/connectors/{connector_id}/toggle-install")
def toggle_install(connector_id: int, current_user: User = Depends(require_permission("datasources:write")), db: Session = Depends(get_db)):
    c = db.get(MarketplaceConnector, connector_id)
    if not c:
        raise HTTPException(status_code=404, detail="Marketplace connector not found.")
    c.is_installed = not c.is_installed
    c.health_status = "healthy" if c.is_installed else "available"
    db.commit()
    return {"id": c.id, "is_installed": c.is_installed, "health_status": c.health_status}

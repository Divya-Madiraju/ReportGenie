"""Enterprise Multi-Tenancy API: quotas, subscription plans, live usage metering, and org rollups."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import AuditLog, BackgroundJob, Dataset, Organization, ReportDefinition, TenantQuota, TenantSubscription, User

router = APIRouter(prefix="/tenants", tags=["Multi-Tenancy & Quotas"])

PLAN_DEFAULTS = {
    "starter": {"max_users": 10, "max_datasets": 20, "max_reports": 40, "max_storage_mb": 1024, "features": ["csv_excel", "pdf_export", "basic_bi"]},
    "growth": {"max_users": 30, "max_datasets": 75, "max_reports": 150, "max_storage_mb": 3072, "features": ["all_connectors", "etl_dag", "ai_insights", "scheduling"]},
    "enterprise": {"max_users": 250, "max_datasets": 1000, "max_reports": 2500, "max_storage_mb": 51200, "features": ["warehouse", "rls_masking", "multi_tenant_audit", "sso_ready", "ai_suite", "unlimited_exports"]},
}


def _ensure_tenant_records(db: Session, org_id: int):
    q = db.query(TenantQuota).filter(TenantQuota.org_id == org_id).first()
    if not q:
        q = TenantQuota(org_id=org_id)
        db.add(q)
    sub = db.query(TenantSubscription).filter(TenantSubscription.org_id == org_id).first()
    if not sub:
        sub = TenantSubscription(org_id=org_id, plan_tier="enterprise", features_json=PLAN_DEFAULTS["enterprise"]["features"])
        db.add(sub)
    db.commit()
    return q, sub


class QuotaUpdateIn(BaseModel):
    max_users: int
    max_datasets: int
    max_reports: int
    max_storage_mb: int


class PlanUpdateIn(BaseModel):
    plan_tier: str  # starter | growth | enterprise


@router.get("/current/usage")
def get_tenant_usage(current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    oid = current_user.org_id
    org = db.get(Organization, oid)
    quota, sub = _ensure_tenant_records(db, oid)
    used_users = db.query(User).filter(User.org_id == oid).count()
    used_ds = db.query(Dataset).filter(Dataset.org_id == oid).count()
    used_rep = db.query(ReportDefinition).filter(ReportDefinition.org_id == oid).count()
    queued_jobs = db.query(BackgroundJob).filter(BackgroundJob.org_id == oid, BackgroundJob.status == "queued").count()
    audit_count = db.query(AuditLog).filter(AuditLog.org_id == oid).count()
    return {
        "organization": {"id": org.id, "name": org.name, "slug": org.slug, "industry": org.industry} if org else {},
        "subscription": {"plan_tier": sub.plan_tier, "status": sub.status, "billing_cycle": sub.billing_cycle, "features": sub.features_json},
        "quotas": {
            "max_users": quota.max_users, "used_users": used_users,
            "max_datasets": quota.max_datasets, "used_datasets": used_ds,
            "max_reports": quota.max_reports, "used_reports": used_rep,
            "max_storage_mb": quota.max_storage_mb, "max_concurrent_jobs": quota.max_concurrent_jobs,
            "queued_jobs": queued_jobs,
        },
        "audit_event_count": audit_count,
    }


@router.patch("/current/quotas")
def update_quotas(payload: QuotaUpdateIn, current_user: User = Depends(require_permission("org:manage")), db: Session = Depends(get_db)):
    quota, _ = _ensure_tenant_records(db, current_user.org_id)
    quota.max_users = max(1, payload.max_users)
    quota.max_datasets = max(1, payload.max_datasets)
    quota.max_reports = max(1, payload.max_reports)
    quota.max_storage_mb = max(100, payload.max_storage_mb)
    db.commit()
    return {"ok": True, "max_users": quota.max_users, "max_datasets": quota.max_datasets, "max_reports": quota.max_reports}


@router.patch("/current/plan")
def update_plan(payload: PlanUpdateIn, current_user: User = Depends(require_permission("org:manage")), db: Session = Depends(get_db)):
    tier = payload.plan_tier.lower()
    if tier not in PLAN_DEFAULTS:
        tier = "enterprise"
    quota, sub = _ensure_tenant_records(db, current_user.org_id)
    spec = PLAN_DEFAULTS[tier]
    sub.plan_tier = tier
    sub.features_json = spec["features"]
    quota.max_users = spec["max_users"]
    quota.max_datasets = spec["max_datasets"]
    quota.max_reports = spec["max_reports"]
    quota.max_storage_mb = spec["max_storage_mb"]
    db.commit()
    return {"plan_tier": tier, "features": sub.features_json}

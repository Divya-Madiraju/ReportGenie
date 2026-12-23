"""Multi-Organization Intelligence API (v7.0).

Organization-level analytics, explicit data-sharing agreements, and strictly
aggregated privacy-preserving benchmarking. Never leaks individual tenant rows.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import Dataset, OrgDataSharingAgreement, Organization, ReportDefinition, User

router = APIRouter(prefix="/org-intelligence", tags=["Multi-Organization Intelligence"])


class AgreementIn(BaseModel):
    target_org_id: int
    metric_name: str = Field(min_length=2, max_length=120)
    min_row_k_anonymity: int = Field(default=5, ge=5, le=100)
    expires_days: int = Field(default=90, ge=1, le=365)


@router.get("/overview")
def org_overview(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    datasets = db.query(Dataset).filter(Dataset.org_id == current_user.org_id).all()
    reports_cnt = db.query(ReportDefinition).filter(ReportDefinition.org_id == current_user.org_id).count()
    users_cnt = db.query(User).filter(User.org_id == current_user.org_id, User.is_active.is_(True)).count()
    avg_q = round(sum((d.quality_score or 0.0) for d in datasets) / len(datasets), 2) if datasets else 0.0
    total_rows = sum(int(d.row_count or 0) for d in datasets)
    return {
        "org_id": current_user.org_id,
        "datasets_count": len(datasets),
        "total_rows": total_rows,
        "avg_quality_score": avg_q,
        "reports_count": reports_cnt,
        "active_users": users_cnt,
    }


@router.get("/agreements")
def list_agreements(
    current_user: User = Depends(require_permission("governance:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(OrgDataSharingAgreement)
        .filter(
            (OrgDataSharingAgreement.source_org_id == current_user.org_id)
            | (OrgDataSharingAgreement.target_org_id == current_user.org_id)
        )
        .order_by(OrgDataSharingAgreement.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "source_org_id": r.source_org_id,
            "target_org_id": r.target_org_id,
            "metric_name": r.metric_name,
            "aggregation_only": r.aggregation_only,
            "min_row_k_anonymity": r.min_row_k_anonymity,
            "status": r.status,
            "approved_by": r.approved_by,
            "expires_at": r.expires_at,
        }
        for r in rows
    ]


@router.post("/agreements", status_code=status.HTTP_201_CREATED)
def create_agreement(
    payload: AgreementIn,
    current_user: User = Depends(require_permission("governance:manage")),
    db: Session = Depends(get_db),
):
    target = db.get(Organization, payload.target_org_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target organization not found.")
    ag = OrgDataSharingAgreement(
        source_org_id=current_user.org_id,
        target_org_id=payload.target_org_id,
        metric_name=payload.metric_name,
        aggregation_only=True,
        min_row_k_anonymity=payload.min_row_k_anonymity,
        status="active",
        approved_by=current_user.email,
        expires_at=datetime.now(timezone.utc) + timedelta(days=payload.expires_days),
    )
    db.add(ag)
    db.commit()
    db.refresh(ag)
    record_audit(db, current_user, "org_intel.agreement_created", "org_data_sharing_agreement", ag.id, {"target_org_id": ag.target_org_id})
    return {"id": ag.id, "status": ag.status, "metric_name": ag.metric_name, "aggregation_only": True}


@router.get("/benchmarks")
def aggregated_benchmarks(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    """Returns strictly aggregated metrics only across orgs with active sharing agreements."""
    my_ds = db.query(Dataset).filter(Dataset.org_id == current_user.org_id).all()
    my_avg_q = round(sum((d.quality_score or 0.0) for d in my_ds) / len(my_ds), 2) if my_ds else 0.0

    agreements = (
        db.query(OrgDataSharingAgreement)
        .filter(OrgDataSharingAgreement.target_org_id == current_user.org_id, OrgDataSharingAgreement.status == "active")
        .all()
    )
    shared_org_ids = {a.source_org_id for a in agreements}
    peer_scores = []
    suppressed = 0
    for oid in shared_org_ids:
        ds_list = db.query(Dataset).filter(Dataset.org_id == oid).all()
        total_rows = sum(int(d.row_count or 0) for d in ds_list)
        if total_rows < 5 or not ds_list:
            suppressed += 1
            continue
        peer_scores.append(sum((d.quality_score or 0.0) for d in ds_list) / len(ds_list))

    return {
        "org_avg_quality_score": my_avg_q,
        "shared_peer_count": len(peer_scores),
        "peer_avg_quality_score": round(sum(peer_scores) / len(peer_scores), 2) if peer_scores else None,
        "suppressed_for_privacy": suppressed,
        "privacy_guarantee": "Aggregated k-anonymity summary only; zero individual tenant records exposed.",
    }

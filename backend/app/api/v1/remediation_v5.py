"""Data Quality Remediation Proposals API (v5.0).

Proposes remediation steps from live profiling without ever silently mutating production datasets.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import Dataset, RemediationProposal, User
from app.services.ingestion_engine import load_dataset_records
from app.services.quality_engine import compute_dataset_profile

router = APIRouter(prefix="/remediation", tags=["Data Quality Remediation"])


class DecisionIn(BaseModel):
    decision: str  # approved | rejected


@router.post("/datasets/{dataset_id}/propose")
def generate_proposals(dataset_id: int, current_user: User = Depends(require_permission("quality:run")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    prof = compute_dataset_profile(load_dataset_records(db, ds), ds.last_refreshed_at)
    created = []
    if prof["duplicate_rows"] > 0:
        p = RemediationProposal(
            org_id=current_user.org_id, dataset_id=ds.id, issue_type="duplicates",
            affected_rows=prof["duplicate_rows"],
            proposed_action=f"Remove {prof['duplicate_rows']} duplicate rows via drop_duplicates ETL step.",
            etl_step_json={"operation": "drop_duplicates", "config": {}},
        )
        db.add(p)
        db.flush()
        created.append({"id": p.id, "issue_type": p.issue_type, "proposed_action": p.proposed_action})

    for col in prof["columns"]:
        if col["null_count"] > 0:
            strat = "median" if col["inferred_kind"] == "numeric" else "mode"
            p = RemediationProposal(
                org_id=current_user.org_id, dataset_id=ds.id, issue_type="missing_values",
                column_name=col["column"], affected_rows=col["null_count"],
                proposed_action=f"Impute {col['null_count']} nulls in '{col['column']}' using {strat}.",
                etl_step_json={"operation": "fill_missing", "config": {"column": col["column"], "strategy": strat}},
            )
            db.add(p)
            db.flush()
            created.append({"id": p.id, "issue_type": p.issue_type, "proposed_action": p.proposed_action})
    db.commit()
    return {"dataset_id": ds.id, "quality_score": prof["overall_score"], "proposals_created": len(created), "proposals": created}


@router.get("/proposals")
def list_proposals(current_user: User = Depends(require_permission("quality:read")), db: Session = Depends(get_db)):
    rows = db.query(RemediationProposal).filter(RemediationProposal.org_id == current_user.org_id).order_by(RemediationProposal.created_at.desc()).limit(100).all()
    return [
        {
            "id": p.id, "dataset_id": p.dataset_id, "issue_type": p.issue_type, "column_name": p.column_name,
            "affected_rows": p.affected_rows, "proposed_action": p.proposed_action, "status": p.status,
            "reviewed_by_email": p.reviewed_by_email, "created_at": p.created_at,
        }
        for p in rows
    ]


@router.post("/proposals/{proposal_id}/decide")
def decide_proposal(proposal_id: int, payload: DecisionIn, current_user: User = Depends(require_permission("quality:write")), db: Session = Depends(get_db)):
    p = db.query(RemediationProposal).filter(RemediationProposal.id == proposal_id, RemediationProposal.org_id == current_user.org_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    dec = payload.decision.lower()
    if dec not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")
    p.status = dec
    p.reviewed_by_email = current_user.email
    db.commit()
    record_audit(db, current_user, f"remediation.{dec}", "remediation_proposal", p.id, {"dataset_id": p.dataset_id})
    return {"id": p.id, "status": p.status, "reviewed_by": p.reviewed_by_email}

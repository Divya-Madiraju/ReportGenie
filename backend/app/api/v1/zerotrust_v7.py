"""Zero-Trust Enterprise Security Center API (v7.0).

Continuous authorization checks, session risk scoring, API credential lifecycle
monitoring, authentication event summary, and security posture reporting.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.core.security import has_permission
from app.db.session import get_db
from app.models import ApiToken, AuditLog, User, ZeroTrustSessionRisk

router = APIRouter(prefix="/zero-trust", tags=["Zero-Trust Security Center"])


class PolicyEvalIn(BaseModel):
    action: str = Field(min_length=2, max_length=120)
    resource: str = Field(default="dataset", max_length=200)
    required_permission: str = Field(default="datasets:read", max_length=80)
    unusual_ip: bool = False
    after_hours: bool = False
    bulk_export: bool = False
    mfa_verified: bool = True


@router.post("/evaluate")
def evaluate_zero_trust_policy(
    payload: PolicyEvalIn,
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    signals = []
    score = 5.0
    permitted = has_permission(current_user.role, payload.required_permission)
    if not permitted:
        score += 55.0
        signals.append("missing_required_permission")
    if payload.unusual_ip:
        score += 25.0
        signals.append("unusual_source_ip")
    if payload.after_hours:
        score += 12.0
        signals.append("after_hours_access")
    if payload.bulk_export:
        score += 22.0
        signals.append("bulk_export_pattern")
    if not payload.mfa_verified:
        score += 20.0
        signals.append("mfa_not_verified")

    score = min(100.0, score)
    if score >= 75:
        level, decision = "critical", "deny"
    elif score >= 50:
        level, decision = "high", "deny" if not permitted else "challenge"
    elif score >= 25:
        level, decision = "medium", "challenge"
    else:
        level, decision = "low", "allow"

    ev = ZeroTrustSessionRisk(
        org_id=current_user.org_id,
        user_id=current_user.id,
        user_email=current_user.email,
        action=payload.action,
        resource=payload.resource,
        risk_score=score,
        risk_level=level,
        decision=decision,
        signals_json=signals,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    if decision != "allow":
        record_audit(db, current_user, f"zerotrust.{decision}", "policy_eval", ev.id, {"risk_score": score, "signals": signals})
    return {
        "id": ev.id,
        "permitted": permitted,
        "risk_score": score,
        "risk_level": level,
        "decision": decision,
        "signals": signals,
    }


@router.get("/events")
def list_risk_events(
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ZeroTrustSessionRisk)
        .filter(ZeroTrustSessionRisk.org_id == current_user.org_id)
        .order_by(ZeroTrustSessionRisk.id.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": r.id,
            "user_email": r.user_email,
            "action": r.action,
            "resource": r.resource,
            "risk_score": r.risk_score,
            "risk_level": r.risk_level,
            "decision": r.decision,
            "signals": r.signals_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/posture")
def security_posture_report(
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    events = db.query(ZeroTrustSessionRisk).filter(ZeroTrustSessionRisk.org_id == current_user.org_id).all()
    tokens = db.query(ApiToken).filter(ApiToken.org_id == current_user.org_id).all()
    auth_logs = (
        db.query(AuditLog)
        .filter(AuditLog.org_id == current_user.org_id, AuditLog.action.like("auth%"))
        .count()
    )
    active_tokens = sum(1 for t in tokens if not t.is_revoked)
    revoked_tokens = len(tokens) - active_tokens
    now = datetime.now(timezone.utc)
    expiring_soon = sum(
        1 for t in tokens
        if not t.is_revoked and t.expires_at and (t.expires_at.replace(tzinfo=timezone.utc) - now).days <= 14
    )
    denied = sum(1 for e in events if e.decision == "deny")
    challenged = sum(1 for e in events if e.decision == "challenge")
    avg_risk = round(sum(e.risk_score for e in events) / len(events), 2) if events else 0.0
    return {
        "total_policy_evaluations": len(events),
        "denied_count": denied,
        "challenged_count": challenged,
        "avg_risk_score": avg_risk,
        "auth_events_logged": auth_logs,
        "api_tokens": {
            "active": active_tokens,
            "revoked": revoked_tokens,
            "expiring_within_14d": expiring_soon,
        },
        "note": "Scores reflect application-level policy heuristics; not an external security certification.",
    }

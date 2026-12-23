"""Enterprise report governance, approval workflows, publishing, and audit trail API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import ApprovalWorkflow, AuditLog, Notification, ReportDefinition, ReportVersion, User

router = APIRouter(prefix="/governance", tags=["Governance & Approvals"])


class ApprovalRequestIn(BaseModel):
    report_id: int
    reviewer_id: Optional[int] = None
    comments: str = ""


class ApprovalDecisionIn(BaseModel):
    decision: str  # approved | rejected
    comments: str = ""


@router.get("/approvals")
def list_approvals(
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_permission("governance:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.org_id == current_user.org_id)
    if status_filter:
        q = q.filter(ApprovalWorkflow.status == status_filter)
    rows = q.order_by(ApprovalWorkflow.created_at.desc()).all()
    reports_map = {r.id: r.name for r in db.query(ReportDefinition).filter(ReportDefinition.org_id == current_user.org_id).all()}
    return [
        {
            "id": a.id,
            "report_id": a.report_id,
            "report_name": reports_map.get(a.report_id, f"Report #{a.report_id}"),
            "report_version": a.report_version,
            "requested_by": a.requested_by,
            "reviewer_id": a.reviewer_id,
            "status": a.status,
            "comments": a.comments,
            "decided_at": a.decided_at,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.post("/approvals", status_code=status.HTTP_201_CREATED)
def submit_for_approval(
    payload: ApprovalRequestIn,
    request: Request,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == payload.report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    wf = ApprovalWorkflow(
        org_id=current_user.org_id,
        report_id=report.id,
        report_version=report.current_version,
        requested_by=current_user.id,
        reviewer_id=payload.reviewer_id,
        status="pending",
        comments=payload.comments,
    )
    report.status = "in_review"
    db.add(wf)
    db.add(Notification(
        org_id=current_user.org_id,
        user_id=payload.reviewer_id,
        title=f"Approval Requested: {report.name}",
        message=f"{current_user.full_name} submitted v{report.current_version} for review.",
        severity="warning",
        category="governance",
        link="/governance",
    ))
    db.commit()
    db.refresh(wf)
    record_audit(db, current_user, "governance.submit", "approval", wf.id, {"report_id": report.id}, request)
    return {"id": wf.id, "status": wf.status, "report_status": report.status}


@router.post("/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionIn,
    request: Request,
    current_user: User = Depends(require_permission("reports:approve")),
    db: Session = Depends(get_db),
):
    wf = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.id == approval_id, ApprovalWorkflow.org_id == current_user.org_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Approval workflow not found.")
    decision = payload.decision.lower()
    if decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")
    wf.status = decision
    wf.reviewer_id = current_user.id
    wf.comments = payload.comments
    wf.decided_at = datetime.now(timezone.utc)
    report = db.get(ReportDefinition, wf.report_id)
    if report:
        report.status = "published" if decision == "approved" else "changes_requested"
        ver = db.query(ReportVersion).filter(ReportVersion.report_id == report.id, ReportVersion.version == wf.report_version).first()
        if ver:
            ver.approval_status = decision
    db.commit()
    record_audit(db, current_user, f"governance.{decision}", "approval", wf.id, {"comments": payload.comments}, request)
    return {"id": wf.id, "status": wf.status, "report_status": report.status if report else ""}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 100,
    action: Optional[str] = None,
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).filter(AuditLog.org_id == current_user.org_id)
    if action:
        q = q.filter(AuditLog.action.contains(action))
    rows = q.order_by(AuditLog.created_at.desc()).limit(min(limit, 300)).all()
    return [
        {
            "id": r.id,
            "user_email": r.user_email,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "ip_address": r.ip_address,
            "details": r.details_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/approvals/summary")
def approvals_summary(
    current_user: User = Depends(require_permission("governance:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.org_id == current_user.org_id).all()
    now = datetime.now(timezone.utc)
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    overdue = 0
    for a in rows:
        counts[a.status] = counts.get(a.status, 0) + 1
        if a.status == "pending" and a.created_at:
            ts = a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)
            if (now - ts).total_seconds() > 48 * 3600:
                overdue += 1
    return {"total": len(rows), "by_status": counts, "overdue_pending_48h": overdue}

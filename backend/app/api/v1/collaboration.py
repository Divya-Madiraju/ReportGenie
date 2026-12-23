"""Report Collaboration API: threaded comments, subscriptions, and expiring share links."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import Notification, ReportComment, ReportDefinition, ReportShareLink, ReportSubscription, User

router = APIRouter(prefix="/collaboration", tags=["Collaboration"])


class CommentIn(BaseModel):
    report_id: int
    section_ref: str = "general"
    body: str = Field(min_length=2, max_length=2000)


class SubscriptionIn(BaseModel):
    report_id: int
    frequency: str = "weekly"
    channel: str = "in_app"


class ShareLinkIn(BaseModel):
    report_id: int
    expires_hours: int = Field(default=72, ge=1, le=2160)
    allowed_roles: List[str] = []


@router.get("/reports/{report_id}/comments")
def list_comments(report_id: int, current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = db.query(ReportComment).filter(ReportComment.report_id == report_id, ReportComment.org_id == current_user.org_id).order_by(ReportComment.created_at.desc()).all()
    return [{"id": c.id, "author_email": c.author_email, "section_ref": c.section_ref, "body": c.body, "resolved": c.resolved, "created_at": c.created_at} for c in rows]


@router.post("/comments", status_code=status.HTTP_201_CREATED)
def add_comment(payload: CommentIn, current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rep = db.query(ReportDefinition).filter(ReportDefinition.id == payload.report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    c = ReportComment(org_id=current_user.org_id, report_id=rep.id, author_id=current_user.id, author_email=current_user.email, section_ref=payload.section_ref, body=payload.body)
    db.add(c)
    if rep.owner_id and rep.owner_id != current_user.id:
        db.add(Notification(org_id=current_user.org_id, user_id=rep.owner_id, title=f"New Comment on {rep.name}", message=f"{current_user.email}: {payload.body[:120]}", severity="info", category="collaboration", link="/collaboration"))
    db.commit()
    db.refresh(c)
    record_audit(db, current_user, "collab.comment", "report", rep.id, {"comment_id": c.id})
    return {"id": c.id, "report_id": rep.id, "body": c.body}


@router.post("/comments/{comment_id}/resolve")
def resolve_comment(comment_id: int, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    c = db.query(ReportComment).filter(ReportComment.id == comment_id, ReportComment.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comment not found.")
    c.resolved = True
    db.commit()
    return {"id": c.id, "resolved": True}


@router.get("/subscriptions")
def list_subscriptions(current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = db.query(ReportSubscription).filter(ReportSubscription.org_id == current_user.org_id, ReportSubscription.user_id == current_user.id).all()
    return [{"id": s.id, "report_id": s.report_id, "frequency": s.frequency, "channel": s.channel, "is_active": s.is_active} for s in rows]


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
def subscribe(payload: SubscriptionIn, current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rep = db.query(ReportDefinition).filter(ReportDefinition.id == payload.report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    s = ReportSubscription(org_id=current_user.org_id, report_id=rep.id, user_id=current_user.id, frequency=payload.frequency, channel=payload.channel)
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "report_id": rep.id, "frequency": s.frequency}


@router.get("/shares")
def list_shares(current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = db.query(ReportShareLink).filter(ReportShareLink.org_id == current_user.org_id).order_by(ReportShareLink.created_at.desc()).all()
    return [
        {"id": s.id, "report_id": s.report_id, "share_token": s.share_token, "expires_at": s.expires_at, "is_revoked": s.is_revoked, "access_count": s.access_count, "allowed_roles": s.allowed_roles_json}
        for s in rows
    ]


@router.post("/shares", status_code=status.HTTP_201_CREATED)
def create_share(payload: ShareLinkIn, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    rep = db.query(ReportDefinition).filter(ReportDefinition.id == payload.report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    tok = f"rgs_{secrets.token_urlsafe(24)}"
    exp = datetime.now(timezone.utc) + timedelta(hours=payload.expires_hours)
    s = ReportShareLink(org_id=current_user.org_id, report_id=rep.id, share_token=tok, created_by=current_user.id, allowed_roles_json=payload.allowed_roles, expires_at=exp)
    db.add(s)
    db.commit()
    db.refresh(s)
    record_audit(db, current_user, "collab.share_create", "report", rep.id, {"expires_at": exp.isoformat()})
    return {"id": s.id, "share_token": tok, "expires_at": exp}


@router.post("/shares/{share_id}/revoke")
def revoke_share(share_id: int, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    s = db.query(ReportShareLink).filter(ReportShareLink.id == share_id, ReportShareLink.org_id == current_user.org_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Share link not found.")
    s.is_revoked = True
    db.commit()
    return {"id": s.id, "is_revoked": True}

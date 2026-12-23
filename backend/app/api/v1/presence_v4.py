"""Collaborative Analytics v4.0: active user presence heartbeats on shared reports & dashboards."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models import User, UserPresenceSession

router = APIRouter(prefix="/presence", tags=["Collaborative Presence"])


class HeartbeatIn(BaseModel):
    resource_type: str  # report | dashboard
    resource_id: str
    active_section: str = "overview"


@router.post("/heartbeat")
def send_heartbeat(payload: HeartbeatIn, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    existing = (
        db.query(UserPresenceSession)
        .filter(
            UserPresenceSession.org_id == current_user.org_id,
            UserPresenceSession.user_id == current_user.id,
            UserPresenceSession.resource_type == payload.resource_type,
            UserPresenceSession.resource_id == str(payload.resource_id),
        )
        .first()
    )
    if existing:
        existing.active_section = payload.active_section
        existing.last_seen_at = now
    else:
        db.add(UserPresenceSession(
            org_id=current_user.org_id, user_id=current_user.id, user_email=current_user.email,
            user_name=current_user.full_name, resource_type=payload.resource_type,
            resource_id=str(payload.resource_id), active_section=payload.active_section, last_seen_at=now,
        ))
    db.commit()
    return {"ok": True, "last_seen_at": now.isoformat()}


@router.get("/active")
def list_active_presence(
    resource_type: str = Query(...),
    resource_id: str = Query(...),
    window_minutes: int = Query(default=10, ge=1, le=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    rows = (
        db.query(UserPresenceSession)
        .filter(
            UserPresenceSession.org_id == current_user.org_id,
            UserPresenceSession.resource_type == resource_type,
            UserPresenceSession.resource_id == str(resource_id),
        )
        .order_by(UserPresenceSession.last_seen_at.desc())
        .all()
    )
    active = []
    for r in rows:
        seen = r.last_seen_at if r.last_seen_at.tzinfo else r.last_seen_at.replace(tzinfo=timezone.utc)
        if seen >= cutoff:
            active.append({
                "user_email": r.user_email,
                "user_name": r.user_name,
                "active_section": r.active_section,
                "last_seen_at": seen.isoformat(),
            })
    return {"resource_type": resource_type, "resource_id": resource_id, "active_users": active}

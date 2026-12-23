"""Advanced IAM API (v5.0): SHA-256 hashed scoped API tokens, session overview, and security metrics."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import ApiToken, AuditLog, User, UserSession

router = APIRouter(prefix="/iam", tags=["Advanced IAM & API Tokens"])


class TokenCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    scopes: List[str] = ["reports:read", "datasets:read"]
    expires_days: int = Field(default=90, ge=1, le=365)


@router.get("/tokens")
def list_tokens(current_user: User = Depends(require_permission("users:read")), db: Session = Depends(get_db)):
    rows = db.query(ApiToken).filter(ApiToken.org_id == current_user.org_id).order_by(ApiToken.created_at.desc()).all()
    return [
        {
            "id": t.id, "name": t.name, "token_prefix": t.token_prefix, "scopes": t.scopes_json,
            "is_revoked": t.is_revoked, "expires_at": t.expires_at, "last_used_at": t.last_used_at, "created_at": t.created_at,
        }
        for t in rows
    ]


@router.post("/tokens", status_code=status.HTTP_201_CREATED)
def create_token(payload: TokenCreateIn, current_user: User = Depends(require_permission("users:manage")), db: Session = Depends(get_db)):
    raw_token = f"rg5_{secrets.token_urlsafe(32)}"
    digest = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    prefix = raw_token[:10]
    exp = datetime.now(timezone.utc) + timedelta(days=payload.expires_days)
    tok = ApiToken(
        org_id=current_user.org_id, user_id=current_user.id, name=payload.name,
        token_prefix=prefix, token_hash=digest, scopes_json=payload.scopes, expires_at=exp,
    )
    db.add(tok)
    db.commit()
    db.refresh(tok)
    # Audit only safe metadata — never log raw token!
    record_audit(db, current_user, "iam.token_create", "api_token", tok.id, {"prefix": prefix, "scopes": payload.scopes})
    return {"id": tok.id, "name": tok.name, "token_prefix": prefix, "token_once": raw_token, "expires_at": exp, "notice": "Store this token securely; it will not be displayed again."}


@router.post("/tokens/{token_id}/revoke")
def revoke_token(token_id: int, current_user: User = Depends(require_permission("users:manage")), db: Session = Depends(get_db)):
    tok = db.query(ApiToken).filter(ApiToken.id == token_id, ApiToken.org_id == current_user.org_id).first()
    if not tok:
        raise HTTPException(status_code=404, detail="API token not found.")
    tok.is_revoked = True
    db.commit()
    record_audit(db, current_user, "iam.token_revoke", "api_token", tok.id, {"prefix": tok.token_prefix})
    return {"id": tok.id, "is_revoked": True}


@router.get("/security-dashboard")
def security_dashboard(current_user: User = Depends(require_permission("users:read")), db: Session = Depends(get_db)):
    oid = current_user.org_id
    return {
        "total_users": db.query(User).filter(User.org_id == oid).count(),
        "mfa_enabled_users": db.query(User).filter(User.org_id == oid, User.mfa_enabled == True).count(),
        "active_api_tokens": db.query(ApiToken).filter(ApiToken.org_id == oid, ApiToken.is_revoked == False).count(),
        "revoked_api_tokens": db.query(ApiToken).filter(ApiToken.org_id == oid, ApiToken.is_revoked == True).count(),
        "active_sessions": db.query(UserSession).filter(UserSession.org_id == oid, UserSession.is_revoked == False).count(),
        "security_events": db.query(AuditLog).filter(AuditLog.org_id == oid, AuditLog.action.like("iam.%")).count(),
    }

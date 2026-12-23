"""Shared FastAPI dependencies for authentication, RBAC, org isolation, and audit logging."""

from __future__ import annotations

from typing import Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token, has_permission
from app.db.session import get_db
from app.models import AuditLog, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "Authentication token required."},
        )
    try:
        payload = decode_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": str(exc)},
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN_TYPE", "message": "Access token required."},
        )
    user_id = int(payload.get("sub", 0))
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "USER_INACTIVE", "message": "User not found or inactive."},
        )
    return user


def require_permission(permission: str) -> Callable:
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if not has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "PERMISSION_DENIED",
                    "message": f"Role '{current_user.role}' lacks required permission '{permission}'.",
                },
            )
        return current_user

    return _checker


def record_audit(
    db: Session,
    user: Optional[User],
    action: str,
    resource_type: str,
    resource_id: str | int = "",
    details: Optional[dict] = None,
    request: Optional[Request] = None,
    org_id: Optional[int] = None,
) -> None:
    resolved_org = org_id if org_id is not None else (user.org_id if user else 0)
    ip = request.client.host if request and request.client else ""
    entry = AuditLog(
        org_id=resolved_org,
        user_id=user.id if user else None,
        user_email=user.email if user else "system",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        ip_address=ip,
        details_json=details or {},
    )
    db.add(entry)
    db.commit()

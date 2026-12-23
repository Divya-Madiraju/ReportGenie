"""Authentication, registration, token refresh, profile, and MFA endpoints."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, record_audit
from app.core.security import (
    ROLES_PERMISSIONS,
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    generate_totp_secret,
    hash_password,
    verify_password,
    verify_totp,
)
from app.db.session import get_db
from app.models import Organization, User
from app.schemas.auth import (
    LoginRequest,
    MFASetupOut,
    MFAVerifyRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _user_to_out(user: User) -> UserOut:
    perms = sorted(ROLES_PERMISSIONS.get(user.role, set()))
    return UserOut(
        id=user.id,
        org_id=user.org_id,
        team_id=user.team_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        job_title=user.job_title,
        is_active=user.is_active,
        mfa_enabled=user.mfa_enabled,
        last_login_at=user.last_login_at,
        permissions=perms,
    )


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "org"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail={"code": "EMAIL_EXISTS", "message": "Email already registered."})

    base_slug = _slugify(payload.organization_name)
    slug = base_slug
    counter = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        counter += 1
        slug = f"{base_slug}-{counter}"

    org = Organization(name=payload.organization_name.strip(), slug=slug, industry=payload.industry)
    db.add(org)
    db.flush()

    user = User(
        org_id=org.id,
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="org_admin",
        job_title="Organization Administrator",
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit(db, user, "auth.register", "user", user.id, {"org_slug": slug}, request=request)
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.org_id, user.role),
        refresh_token=create_refresh_token(str(user.id), user.org_id, user.role),
        user=_user_to_out(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail={"code": "ACCOUNT_DISABLED", "message": "Account is disabled."})

    if user.mfa_enabled:
        secret = decrypt_secret(user.mfa_secret_encrypted)
        if not payload.totp_code or not verify_totp(secret, payload.totp_code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "MFA_REQUIRED", "message": "Valid 6-digit MFA code required."},
            )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    record_audit(db, user, "auth.login", "user", user.id, request=request)
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.org_id, user.role),
        refresh_token=create_refresh_token(str(user.id), user.org_id, user.role),
        user=_user_to_out(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        claims = decode_token(payload.refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail={"code": "INVALID_REFRESH", "message": str(exc)}) from exc
    if claims.get("type") != "refresh":
        raise HTTPException(status_code=401, detail={"code": "INVALID_REFRESH", "message": "Refresh token expected."})
    user = db.get(User, int(claims.get("sub", 0)))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail={"code": "USER_INACTIVE", "message": "User inactive."})
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.org_id, user.role),
        refresh_token=create_refresh_token(str(user.id), user.org_id, user.role),
        user=_user_to_out(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _user_to_out(current_user)


@router.post("/mfa/setup", response_model=MFASetupOut)
def setup_mfa(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret = generate_totp_secret()
    current_user.mfa_secret_encrypted = encrypt_secret(secret)
    db.commit()
    uri = f"otpauth://totp/ReportGenie:{current_user.email}?secret={secret}&issuer=ReportGenie"
    return MFASetupOut(secret=secret, provisioning_uri=uri)


@router.post("/mfa/verify")
def verify_and_enable_mfa(
    payload: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    secret = decrypt_secret(current_user.mfa_secret_encrypted)
    if not secret or not verify_totp(secret, payload.code):
        raise HTTPException(status_code=400, detail={"code": "INVALID_MFA", "message": "Invalid verification code."})
    current_user.mfa_enabled = True
    db.commit()
    record_audit(db, current_user, "auth.mfa_enabled", "user", current_user.id)
    return {"mfa_enabled": True}

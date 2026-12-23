"""User, team, and organization administration endpoints (org-isolated)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.v1.auth import _user_to_out
from app.api.v1.deps import record_audit, require_permission
from app.core.security import ROLE_HIERARCHY, ROLES_PERMISSIONS, hash_password
from app.db.session import get_db
from app.models import Organization, Team, User
from app.schemas.auth import OrganizationOut, OrganizationUpdate, TeamCreate, TeamOut, UserCreate, UserOut, UserUpdate

router = APIRouter(tags=["Users & Organizations"])


@router.get("/organizations/current", response_model=OrganizationOut)
def get_current_org(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, current_user.org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.patch("/organizations/current", response_model=OrganizationOut)
def update_current_org(
    payload: OrganizationUpdate,
    request: Request,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, current_user.org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(org, field, val)
    db.commit()
    db.refresh(org)
    record_audit(db, current_user, "org.update", "organization", org.id, payload.model_dump(exclude_unset=True), request)
    return org


@router.get("/organizations/teams", response_model=List[TeamOut])
def list_teams(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    return db.query(Team).filter(Team.org_id == current_user.org_id).order_by(Team.name).all()


@router.post("/organizations/teams", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
def create_team(
    payload: TeamCreate,
    request: Request,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    exists = db.query(Team).filter(Team.org_id == current_user.org_id, Team.name == payload.name).first()
    if exists:
        raise HTTPException(status_code=409, detail="Team with this name already exists.")
    team = Team(org_id=current_user.org_id, **payload.model_dump())
    db.add(team)
    db.commit()
    db.refresh(team)
    record_audit(db, current_user, "team.create", "team", team.id, {"name": team.name}, request)
    return team


@router.get("/roles")
def list_roles(current_user: User = Depends(require_permission("users:read"))):
    return [
        {"name": role, "permissions": sorted(ROLES_PERMISSIONS.get(role, set()))}
        for role in ROLE_HIERARCHY
    ]


@router.get("/users", response_model=List[UserOut])
def list_users(
    current_user: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
):
    users = db.query(User).filter(User.org_id == current_user.org_id).order_by(User.created_at.desc()).all()
    return [_user_to_out(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    if payload.role not in ROLES_PERMISSIONS:
        raise HTTPException(status_code=400, detail=f"Unknown role: {payload.role}")
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="User email already exists.")
    user = User(
        org_id=current_user.org_id,
        team_id=payload.team_id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
        job_title=payload.job_title,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit(db, current_user, "user.create", "user", user.id, {"email": user.email, "role": user.role}, request)
    return _user_to_out(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    current_user: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id, User.org_id == current_user.org_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    data = payload.model_dump(exclude_unset=True)
    if "role" in data and data["role"] not in ROLES_PERMISSIONS:
        raise HTTPException(status_code=400, detail=f"Unknown role: {data['role']}")
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    record_audit(db, current_user, "user.update", "user", user.id, data, request)
    return _user_to_out(user)

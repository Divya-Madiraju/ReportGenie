"""Auth, user, organization, team, and RBAC Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

_EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class LoginRequest(BaseModel):
    email: str = Field(pattern=_EMAIL_PATTERN)
    password: str = Field(min_length=1)
    totp_code: Optional[str] = None


class RegisterRequest(BaseModel):
    email: str = Field(pattern=_EMAIL_PATTERN)
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    organization_name: str = Field(min_length=2, max_length=200)
    industry: str = "enterprise"


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: "UserOut"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserCreate(BaseModel):
    email: str = Field(pattern=_EMAIL_PATTERN)
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: str = "viewer"
    job_title: str = ""
    team_id: Optional[int] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    job_title: Optional[str] = None
    team_id: Optional[int] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    org_id: int
    team_id: Optional[int] = None
    email: str
    full_name: str
    role: str
    job_title: str
    is_active: bool
    mfa_enabled: bool
    last_login_at: Optional[datetime] = None
    permissions: List[str] = []

    model_config = {"from_attributes": True}


class OrganizationOut(BaseModel):
    id: int
    name: str
    slug: str
    industry: str
    timezone: str
    is_active: bool
    settings_json: dict = {}

    model_config = {"from_attributes": True}


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    industry: Optional[str] = None
    timezone: Optional[str] = None
    settings_json: Optional[dict] = None


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    department: str = "General"
    description: str = ""


class TeamOut(BaseModel):
    id: int
    org_id: int
    name: str
    department: str
    description: str

    model_config = {"from_attributes": True}


class MFASetupOut(BaseModel):
    secret: str
    provisioning_uri: str


class MFAVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)

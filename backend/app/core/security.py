"""Security primitives: password hashing, JWT tokens, Fernet credential encryption, TOTP MFA, RBAC."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.core.config import settings

# Enterprise RBAC role definitions and granular permissions
ROLES_PERMISSIONS: Dict[str, Set[str]] = {
    "super_admin": {"*"},
    "org_admin": {
        "org:read", "org:manage",
        "users:read", "users:manage",
        "datasources:read", "datasources:write", "datasources:delete",
        "ingestion:read", "ingestion:run",
        "etl:read", "etl:write", "etl:run",
        "datasets:read", "datasets:write", "datasets:delete",
        "quality:read", "quality:write", "quality:run",
        "reports:read", "reports:write", "reports:delete", "reports:export", "reports:approve", "reports:publish",
        "templates:read", "templates:write",
        "schedules:read", "schedules:write", "schedules:run",
        "dashboards:read", "dashboards:write", "dashboards:delete",
        "analytics:read", "analytics:run",
        "automation:read", "automation:write", "automation:run",
        "audit:read",
        "governance:read", "governance:manage",
    },
    "reporting_manager": {
        "org:read", "users:read",
        "datasources:read", "ingestion:read", "etl:read",
        "datasets:read", "quality:read", "quality:run",
        "reports:read", "reports:write", "reports:export", "reports:approve", "reports:publish",
        "templates:read", "templates:write",
        "schedules:read", "schedules:write", "schedules:run",
        "dashboards:read", "dashboards:write",
        "analytics:read", "analytics:run",
        "automation:read", "automation:write",
        "governance:read", "audit:read",
    },
    "data_analyst": {
        "org:read",
        "datasources:read", "datasources:write",
        "ingestion:read", "ingestion:run",
        "etl:read", "etl:write", "etl:run",
        "datasets:read", "datasets:write",
        "quality:read", "quality:write", "quality:run",
        "reports:read", "reports:write", "reports:export",
        "templates:read", "templates:write",
        "schedules:read", "schedules:write",
        "dashboards:read", "dashboards:write",
        "analytics:read", "analytics:run",
        "automation:read",
    },
    "report_creator": {
        "org:read", "datasources:read", "datasets:read", "quality:read",
        "reports:read", "reports:write", "reports:export",
        "templates:read", "templates:write",
        "schedules:read", "schedules:write",
        "dashboards:read", "dashboards:write",
        "analytics:read",
    },
    "report_reviewer": {
        "org:read", "datasets:read", "quality:read",
        "reports:read", "reports:export", "reports:approve",
        "templates:read", "dashboards:read", "analytics:read", "governance:read",
    },
    "business_manager": {
        "org:read", "datasets:read", "quality:read",
        "reports:read", "reports:export", "reports:approve",
        "templates:read", "schedules:read",
        "dashboards:read", "dashboards:write",
        "analytics:read", "analytics:run", "governance:read",
    },
    "viewer": {
        "org:read", "datasets:read", "quality:read",
        "reports:read", "reports:export",
        "templates:read", "dashboards:read", "analytics:read",
    },
}

ROLE_HIERARCHY: List[str] = [
    "super_admin",
    "org_admin",
    "reporting_manager",
    "data_analyst",
    "report_creator",
    "report_reviewer",
    "business_manager",
    "viewer",
]


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, org_id: int, role: str, extra: Optional[Dict[str, Any]] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "sub": str(subject),
        "org_id": org_id,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": expire,
        "jti": secrets.token_hex(12),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str, org_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(subject),
        "org_id": org_id,
        "role": role,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": expire,
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise ValueError(f"Invalid or expired token: {exc}") from exc


def has_permission(role: str, permission: str) -> bool:
    perms = ROLES_PERMISSIONS.get(role, set())
    if "*" in perms or permission in perms:
        return True
    domain = permission.split(":")[0]
    return f"{domain}:*" in perms


def _derive_fernet_key() -> bytes:
    if settings.ENCRYPTION_KEY:
        raw = settings.ENCRYPTION_KEY.encode("utf-8")
        try:
            Fernet(raw)
            return raw
        except Exception:
            pass
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    f = Fernet(_derive_fernet_key())
    return f.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    f = Fernet(_derive_fernet_key())
    try:
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""


def encrypt_json(data: Dict[str, Any]) -> str:
    return encrypt_secret(json.dumps(data))


def decrypt_json(ciphertext: str) -> Dict[str, Any]:
    raw = decrypt_secret(ciphertext)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def mask_sensitive_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    sensitive_keys = {"password", "secret", "token", "api_key", "apikey", "private_key", "passphrase", "credential"}
    masked: Dict[str, Any] = {}
    for k, v in data.items():
        if any(s in k.lower() for s in sensitive_keys) and isinstance(v, str) and v:
            masked[k] = "••••••••"
        elif isinstance(v, dict):
            masked[k] = mask_sensitive_dict(v)
        else:
            masked[k] = v
    return masked


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("utf-8").rstrip("=")


def compute_totp(secret: str, interval: int = 30, timestamp: Optional[int] = None) -> str:
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded.upper(), casefold=True)
    counter = int((timestamp if timestamp is not None else time.time()) // interval)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code:06d}"


def verify_totp(secret: str, code: str, window: int = 1) -> bool:
    if not secret or not code or len(code) != 6 or not code.isdigit():
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        expected = compute_totp(secret, timestamp=now + delta * 30)
        if hmac.compare_digest(expected, code):
            return True
    return False


def generate_api_token(prefix: str = "rg") -> str:
    return f"{prefix}_{secrets.token_urlsafe(24)}"

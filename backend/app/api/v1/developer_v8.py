"""Developer Platform & Integration Governance API (v8.0).

Reuses v5.0 ApiToken (never exposes plaintext secrets). Adds versioned API
integration registry, HMAC-SHA256 signed webhooks with safe simulated delivery
logs & retry policy metadata, rate-limit summary, and developer versioning docs.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import ApiToken, DeveloperIntegration, User, WebhookDeliveryLog, WebhookEndpoint

router = APIRouter(prefix="/developer", tags=["Developer Integrations"])


class IntegrationIn(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    api_version: str = Field(default="v1", pattern="^v[1-9][0-9]*$")
    rate_limit_rpm: int = Field(default=120, ge=10, le=10000)
    scopes: List[str] = ["reports:read", "datasets:read"]
    description: str = ""


class WebhookIn(BaseModel):
    integration_id: Optional[int] = None
    url: str = Field(min_length=8, max_length=400, pattern=r"^https?://.+")
    events: List[str] = ["report.generated", "dq.incident"]
    max_retries: int = Field(default=3, ge=0, le=10)


class TestWebhookIn(BaseModel):
    event_type: str = "report.generated"
    payload: dict = {"sample": True, "source": "reportgenie_v8"}


@router.get("/overview")
def developer_overview(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    oid = current_user.org_id
    tokens = db.query(ApiToken).filter(ApiToken.org_id == oid).all()
    integrations = db.query(DeveloperIntegration).filter(DeveloperIntegration.org_id == oid).all()
    webhooks = db.query(WebhookEndpoint).filter(WebhookEndpoint.org_id == oid).all()
    return {
        "integrations_count": len(integrations),
        "active_tokens": sum(1 for t in tokens if not t.is_revoked),
        "webhooks_count": len(webhooks),
        "api_versioning_policy": {
            "current_stable": "v1",
            "deprecation_window_days": 180,
            "guideline": "Additive fields stay in v1; breaking schema changes ship under a new versioned prefix (/api/v2).",
        },
        "examples": [
            {"title": "List datasets", "curl": "curl -H 'Authorization: Bearer <TOKEN>' http://localhost:8000/api/v1/datasets"},
            {"title": "Validate contract", "curl": "curl -X POST -H 'Authorization: Bearer <TOKEN>' http://localhost:8000/api/v1/contracts/1/validate"},
        ],
    }


@router.get("/integrations")
def list_integrations(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(DeveloperIntegration).filter(DeveloperIntegration.org_id == current_user.org_id).order_by(DeveloperIntegration.id.desc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "api_version": r.api_version,
            "owner_email": r.owner_email,
            "status": r.status,
            "rate_limit_rpm": r.rate_limit_rpm,
            "scopes": r.scopes_json,
            "description": r.description,
        }
        for r in rows
    ]


@router.post("/integrations", status_code=status.HTTP_201_CREATED)
def register_integration(
    payload: IntegrationIn,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    rec = DeveloperIntegration(
        org_id=current_user.org_id,
        name=payload.name,
        api_version=payload.api_version,
        owner_email=current_user.email,
        rate_limit_rpm=payload.rate_limit_rpm,
        scopes_json=payload.scopes,
        description=payload.description,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    record_audit(db, current_user, "developer.integration_registered", "developer_integration", rec.id, {"name": rec.name})
    return {"id": rec.id, "name": rec.name, "api_version": rec.api_version, "status": rec.status}


@router.get("/webhooks")
def list_webhooks(
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(WebhookEndpoint).filter(WebhookEndpoint.org_id == current_user.org_id).order_by(WebhookEndpoint.id.desc()).all()
    return [
        {
            "id": w.id,
            "integration_id": w.integration_id,
            "url": w.url,
            "events": w.events_json,
            "secret_prefix": w.secret_prefix,
            "max_retries": w.max_retries,
            "is_active": w.is_active,
            "failure_count": w.failure_count,
        }
        for w in rows
    ]


@router.post("/webhooks", status_code=status.HTTP_201_CREATED)
def register_webhook(
    payload: WebhookIn,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    raw_secret = f"whsec_{secrets.token_urlsafe(24)}"
    digest = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
    wh = WebhookEndpoint(
        org_id=current_user.org_id,
        integration_id=payload.integration_id,
        url=payload.url,
        events_json=payload.events,
        secret_hash=digest,
        secret_prefix=raw_secret[:12],
        max_retries=payload.max_retries,
    )
    db.add(wh)
    db.commit()
    db.refresh(wh)
    record_audit(db, current_user, "developer.webhook_registered", "webhook_endpoint", wh.id, {"prefix": wh.secret_prefix})
    return {
        "id": wh.id,
        "url": wh.url,
        "secret_prefix": wh.secret_prefix,
        "signing_secret_once": raw_secret,
        "notice": "Store securely; plaintext secret is never stored or displayed again.",
    }


@router.post("/webhooks/{webhook_id}/test-delivery")
def simulate_signed_delivery(
    webhook_id: int,
    payload: TestWebhookIn,
    current_user: User = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    wh = db.query(WebhookEndpoint).filter(WebhookEndpoint.id == webhook_id, WebhookEndpoint.org_id == current_user.org_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found.")
    body = json.dumps(payload.payload, sort_keys=True).encode("utf-8")
    # Signs using stored hash key so plaintext secret is never persisted on server
    sig = hmac.new(wh.secret_hash.encode("utf-8"), body, hashlib.sha256).hexdigest()
    log = WebhookDeliveryLog(
        org_id=current_user.org_id,
        webhook_id=wh.id,
        event_type=payload.event_type,
        signature_sha256=sig,
        attempt_count=1,
        status="simulated_delivered",
        payload_preview_json=payload.payload,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return {
        "delivery_id": log.id,
        "webhook_id": wh.id,
        "event_type": log.event_type,
        "signature_sha256": sig,
        "status": log.status,
    }


@router.get("/webhooks/{webhook_id}/deliveries")
def list_deliveries(
    webhook_id: int,
    current_user: User = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
):
    wh = db.query(WebhookEndpoint).filter(WebhookEndpoint.id == webhook_id, WebhookEndpoint.org_id == current_user.org_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found.")
    rows = db.query(WebhookDeliveryLog).filter(WebhookDeliveryLog.webhook_id == wh.id).order_by(WebhookDeliveryLog.id.desc()).limit(50).all()
    return [
        {
            "id": d.id,
            "event_type": d.event_type,
            "signature_sha256": d.signature_sha256[:16],
            "attempt_count": d.attempt_count,
            "status": d.status,
            "created_at": d.created_at,
        }
        for d in rows
    ]

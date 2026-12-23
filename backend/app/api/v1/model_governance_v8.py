"""AI Model Risk & Governance API (v8.0).

Extends v6.0 ModelRegistryEntry & ModelExperimentRun (single model registry —
NO duplicate registry). Adds model risk cards, intended use, risk tiers,
group-level performance/disparity checks when data supports it, deployment
approval workflow, and audit trail.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import Dataset, ModelRegistryEntry, ModelRiskCard, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/model-governance", tags=["AI Model Risk & Governance"])


class RiskCardIn(BaseModel):
    registry_id: int
    dataset_id: Optional[int] = None
    intended_use: str = Field(min_length=4, max_length=2000)
    limitations: str = ""
    risk_tier: str = Field(default="medium", pattern="^(low|medium|high|critical)$")


class GovernanceDecisionIn(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    notes: str = ""


class BiasCheckIn(BaseModel):
    dataset_id: int
    group_col: str
    outcome_col: str


def _serialize_card(c: ModelRiskCard, model: Optional[ModelRegistryEntry]) -> dict:
    return {
        "id": c.id,
        "registry_id": c.registry_id,
        "model_name": model.name if model else f"Model #{c.registry_id}",
        "active_version": model.active_version if model else None,
        "stage": model.stage if model else "unknown",
        "owner_email": c.owner_email,
        "dataset_id": c.dataset_id,
        "intended_use": c.intended_use,
        "limitations": c.limitations,
        "risk_tier": c.risk_tier,
        "approval_status": c.approval_status,
        "approved_by": c.approved_by,
        "approved_at": c.approved_at,
        "fairness_metrics": c.fairness_metrics_json,
        "review_history": c.review_history_json,
    }


@router.get("/cards")
def list_risk_cards(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    cards = db.query(ModelRiskCard).filter(ModelRiskCard.org_id == current_user.org_id).order_by(ModelRiskCard.id.desc()).all()
    models = {m.id: m for m in db.query(ModelRegistryEntry).filter(ModelRegistryEntry.org_id == current_user.org_id).all()}
    return [_serialize_card(c, models.get(c.registry_id)) for c in cards]


@router.post("/cards", status_code=status.HTTP_201_CREATED)
def upsert_risk_card(
    payload: RiskCardIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    model = db.query(ModelRegistryEntry).filter(ModelRegistryEntry.id == payload.registry_id, ModelRegistryEntry.org_id == current_user.org_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Registered model not found in v6 Model Registry.")
    card = db.query(ModelRiskCard).filter(ModelRiskCard.org_id == current_user.org_id, ModelRiskCard.registry_id == model.id).first()
    event = {"at": datetime.now(timezone.utc).isoformat(), "actor": current_user.email, "action": "card_updated", "risk_tier": payload.risk_tier}
    if card:
        card.dataset_id = payload.dataset_id
        card.intended_use = payload.intended_use
        card.limitations = payload.limitations
        card.risk_tier = payload.risk_tier
        card.approval_status = "pending_review"
        card.review_history_json = list(card.review_history_json or []) + [event]
    else:
        card = ModelRiskCard(
            org_id=current_user.org_id,
            registry_id=model.id,
            owner_email=current_user.email,
            dataset_id=payload.dataset_id,
            intended_use=payload.intended_use,
            limitations=payload.limitations,
            risk_tier=payload.risk_tier,
            approval_status="pending_review",
            review_history_json=[event],
        )
        db.add(card)
    db.commit()
    db.refresh(card)
    record_audit(db, current_user, "model_gov.card_saved", "model_risk_card", card.id, {"registry_id": model.id, "risk_tier": card.risk_tier})
    return _serialize_card(card, model)


@router.post("/cards/{card_id}/review")
def review_risk_card(
    card_id: int,
    payload: GovernanceDecisionIn,
    current_user: User = Depends(require_permission("governance:manage")),
    db: Session = Depends(get_db),
):
    card = db.query(ModelRiskCard).filter(ModelRiskCard.id == card_id, ModelRiskCard.org_id == current_user.org_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Model risk card not found.")
    card.approval_status = payload.decision
    card.approved_by = current_user.email
    card.approved_at = datetime.now(timezone.utc)
    card.review_history_json = list(card.review_history_json or []) + [{
        "at": card.approved_at.isoformat(),
        "actor": current_user.email,
        "action": f"review_{payload.decision}",
        "notes": payload.notes,
    }]
    model = db.get(ModelRegistryEntry, card.registry_id)
    if model and payload.decision == "approved":
        model.stage = "production"
    db.commit()
    record_audit(db, current_user, f"model_gov.{payload.decision}", "model_risk_card", card.id, {"notes": payload.notes})
    return _serialize_card(card, model)


@router.post("/cards/{card_id}/bias-check")
def evaluate_group_disparity(
    card_id: int,
    payload: BiasCheckIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    card = db.query(ModelRiskCard).filter(ModelRiskCard.id == card_id, ModelRiskCard.org_id == current_user.org_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Model risk card not found.")
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    groups: Dict[str, list[float]] = {}
    for row in records:
        g = str(row.get(payload.group_col, "unknown"))
        try:
            v = float(row.get(payload.outcome_col))
            if np.isfinite(v):
                groups.setdefault(g, []).append(v)
        except (TypeError, ValueError):
            continue
    valid = {k: v for k, v in groups.items() if len(v) >= 2}
    if len(valid) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 groups with >=2 numeric observations each to compute disparity.")

    means = {k: round(float(np.mean(v)), 3) for k, v in valid.items()}
    max_m = max(means.values())
    min_m = min(means.values())
    ratio = round((min_m / max_m), 3) if max_m > 0 else None
    metrics = {
        "group_col": payload.group_col,
        "outcome_col": payload.outcome_col,
        "group_means": means,
        "max_minus_min_gap": round(max_m - min_m, 3),
        "disparity_ratio": ratio,
        "note": "Descriptive group outcome comparison only; domain review is required before determining fairness or bias.",
    }
    card.fairness_metrics_json = metrics
    db.commit()
    return metrics

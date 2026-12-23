"""Decision Intelligence API (v9.0).

Compares business decision scenarios using authorized datasets, forecasts, and
weighted scoring criteria; explains recommendations transparently; and tracks
predicted vs actual outcomes over time.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, DecisionScenario, ForecastBacktestRun, User

router = APIRouter(prefix="/decisions", tags=["Decision Intelligence"])


class ScenarioOptionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    expected_impact: float
    cost: float = Field(default=0.0, ge=0.0)
    risk_score: float = Field(default=0.3, ge=0.0, le=1.0)


class DecisionCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=220)
    dataset_id: Optional[int] = None
    forecast_run_id: Optional[int] = None
    risk_penalty_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    options: List[ScenarioOptionIn] = Field(min_length=2, max_length=10)


class OutcomeIn(BaseModel):
    actual_outcome: float


def _serialize(d: DecisionScenario) -> dict:
    err = None
    if d.predicted_outcome is not None and d.actual_outcome is not None:
        err = round(d.actual_outcome - d.predicted_outcome, 2)
    return {
        "id": d.id,
        "title": d.title,
        "dataset_id": d.dataset_id,
        "forecast_run_id": d.forecast_run_id,
        "options": d.options_json,
        "recommended_option": d.recommended_option,
        "rationale": d.rationale,
        "predicted_outcome": d.predicted_outcome,
        "actual_outcome": d.actual_outcome,
        "prediction_error": err,
        "owner_email": d.owner_email,
        "created_at": d.created_at,
    }


@router.get("/scenarios")
def list_scenarios(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(DecisionScenario).filter(DecisionScenario.org_id == current_user.org_id).order_by(DecisionScenario.id.desc()).all()
    return [_serialize(d) for d in rows]


@router.post("/scenarios", status_code=status.HTTP_201_CREATED)
def evaluate_decision_scenario(
    payload: DecisionCreateIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    if payload.dataset_id is not None:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Authorized dataset not found.")
    forecast_note = ""
    if payload.forecast_run_id is not None:
        fr = db.query(ForecastBacktestRun).filter(ForecastBacktestRun.id == payload.forecast_run_id, ForecastBacktestRun.org_id == current_user.org_id).first()
        if not fr:
            raise HTTPException(status_code=404, detail="Forecast run not found.")
        forecast_note = f" Linked forecast #{fr.id} ({fr.metric_col}, RMSE={fr.rmse})."

    scored = []
    for opt in payload.options:
        net = opt.expected_impact - opt.cost
        risk_adj = net * (1.0 - payload.risk_penalty_weight * opt.risk_score)
        scored.append({**opt.model_dump(), "net_value": round(net, 2), "risk_adjusted_score": round(risk_adj, 2)})
    scored.sort(key=lambda x: x["risk_adjusted_score"], reverse=True)
    best = scored[0]
    rationale = (
        f"'{best['name']}' ranks highest with risk-adjusted score {best['risk_adjusted_score']} "
        f"(net value {best['net_value']}, risk {best['risk_score']}, penalty weight {payload.risk_penalty_weight})."
        + forecast_note
        + " Note: projections are estimates; validate assumptions before execution."
    )
    rec = DecisionScenario(
        org_id=current_user.org_id,
        title=payload.title,
        dataset_id=payload.dataset_id,
        forecast_run_id=payload.forecast_run_id,
        options_json=scored,
        recommended_option=best["name"],
        rationale=rationale,
        predicted_outcome=best["net_value"],
        owner_email=current_user.email,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize(rec)


@router.post("/scenarios/{scenario_id}/actual")
def record_actual_outcome(
    scenario_id: int,
    payload: OutcomeIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    rec = db.query(DecisionScenario).filter(DecisionScenario.id == scenario_id, DecisionScenario.org_id == current_user.org_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Decision scenario not found.")
    rec.actual_outcome = payload.actual_outcome
    db.commit()
    return _serialize(rec)

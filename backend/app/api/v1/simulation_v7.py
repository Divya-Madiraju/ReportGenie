"""Enterprise Digital Twin & Simulation API (v7.0).

Monte Carlo and deterministic scenario simulations for financial, demand,
operational, and resource planning. All outputs are explicitly labeled as
simulated estimates rather than measured real-world outcomes.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import SimulationRun, User

router = APIRouter(prefix="/simulations", tags=["Digital Twin Simulator"])


class SimulationIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    domain: str = Field(default="financial", pattern="^(financial|demand|operational|resource)$")
    dataset_id: Optional[int] = None
    base_value: float = Field(gt=0)
    growth_mean_pct: float = Field(default=5.0, ge=-80.0, le=200.0)
    volatility_pct: float = Field(default=12.0, ge=0.0, le=100.0)
    cost_ratio_pct: float = Field(default=62.0, ge=0.0, le=150.0)
    periods: int = Field(default=12, ge=1, le=60)
    iterations: int = Field(default=250, ge=50, le=2000)
    seed: int = 42


@router.get("")
def list_simulations(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SimulationRun)
        .filter(SimulationRun.org_id == current_user.org_id)
        .order_by(SimulationRun.id.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "domain": r.domain,
            "version": r.version,
            "is_simulated_estimate": r.is_simulated_estimate,
            "iterations": r.iterations,
            "parameters": r.parameters_json,
            "summary": r.summary_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/run", status_code=status.HTTP_201_CREATED)
def run_simulation(
    payload: SimulationIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    existing_cnt = (
        db.query(SimulationRun)
        .filter(SimulationRun.org_id == current_user.org_id, SimulationRun.name == payload.name)
        .count()
    )
    rng = np.random.default_rng(payload.seed)
    mu = payload.growth_mean_pct / 100.0 / payload.periods
    sigma = payload.volatility_pct / 100.0 / np.sqrt(payload.periods)
    cost_r = payload.cost_ratio_pct / 100.0

    shocks = rng.normal(loc=mu, scale=sigma, size=(payload.iterations, payload.periods))
    trajectories = payload.base_value * np.cumprod(np.clip(1.0 + shocks, 0.05, 5.0), axis=1)
    finals = trajectories[:, -1]
    net_finals = finals * (1.0 - cost_r)

    period_series = []
    for t in range(payload.periods):
        col = trajectories[:, t]
        period_series.append({
            "name": f"P{t + 1}",
            "p10": round(float(np.percentile(col, 10)), 2),
            "p50": round(float(np.percentile(col, 50)), 2),
            "p90": round(float(np.percentile(col, 90)), 2),
        })

    summary = {
        "label": "SIMULATED ESTIMATE — NOT REAL-WORLD MEASUREMENT",
        "terminal_p10": round(float(np.percentile(finals, 10)), 2),
        "terminal_p50_median": round(float(np.percentile(finals, 50)), 2),
        "terminal_p90": round(float(np.percentile(finals, 90)), 2),
        "terminal_mean": round(float(np.mean(finals)), 2),
        "estimated_net_p50": round(float(np.percentile(net_finals, 50)), 2),
        "loss_probability_pct": round(float(np.mean(net_finals < 0) * 100.0), 2),
        "period_trajectory": period_series,
    }
    rec = SimulationRun(
        org_id=current_user.org_id,
        dataset_id=payload.dataset_id,
        name=payload.name,
        domain=payload.domain,
        version=existing_cnt + 1,
        is_simulated_estimate=True,
        iterations=payload.iterations,
        parameters_json=payload.model_dump(),
        summary_json=summary,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "name": rec.name,
        "domain": rec.domain,
        "version": rec.version,
        "is_simulated_estimate": True,
        "iterations": rec.iterations,
        "summary": summary,
    }


@router.get("/compare")
def compare_simulations(
    ids: str,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    id_list = [int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
    if not id_list:
        raise HTTPException(status_code=400, detail="Provide comma-separated simulation IDs.")
    rows = (
        db.query(SimulationRun)
        .filter(SimulationRun.org_id == current_user.org_id, SimulationRun.id.in_(id_list))
        .all()
    )
    return {
        "is_simulated_estimate": True,
        "scenarios": [
            {
                "id": r.id,
                "name": r.name,
                "version": r.version,
                "domain": r.domain,
                "p10": r.summary_json.get("terminal_p10"),
                "p50": r.summary_json.get("terminal_p50_median"),
                "p90": r.summary_json.get("terminal_p90"),
                "estimated_net_p50": r.summary_json.get("estimated_net_p50"),
            }
            for r in rows
        ],
    }

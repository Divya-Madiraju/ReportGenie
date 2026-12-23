"""Causal & Prescriptive Analytics API (v7.0).

Observational relationship exploration, what-if scenario comparison, sensitivity
analysis, and constraint-based grid optimization. Always distinguishes correlation
from causation and surfaces explicit uncertainty notes.
"""

from __future__ import annotations

from typing import List

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from scipy import stats
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import CausalAnalysisRun, Dataset, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/causal", tags=["Causal & Prescriptive Analytics"])

_CAUSAL_CAVEAT = (
    "Statistical association and linear slope reflect observational correlation only. "
    "They do NOT establish causation without randomized experiments, instrumental variables, "
    "or confirmed control of confounding factors."
)


class CausalExploreIn(BaseModel):
    dataset_id: int
    name: str = Field(default="Causal Exploration", min_length=2, max_length=200)
    treatment_col: str
    outcome_col: str
    what_if_deltas_pct: List[float] = Field(default=[-10.0, 0.0, 10.0, 20.0])


class OptimizeIn(BaseModel):
    budget: float = Field(gt=0)
    unit_cost_a: float = Field(gt=0)
    unit_return_a: float = Field(gt=0)
    unit_cost_b: float = Field(gt=0)
    unit_return_b: float = Field(gt=0)
    min_a: int = Field(default=0, ge=0)
    min_b: int = Field(default=0, ge=0)
    max_total_units: int = Field(default=200, ge=1, le=5000)


@router.get("/runs")
def list_causal_runs(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(CausalAnalysisRun)
        .filter(CausalAnalysisRun.org_id == current_user.org_id)
        .order_by(CausalAnalysisRun.id.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "dataset_id": r.dataset_id,
            "treatment_col": r.treatment_col,
            "outcome_col": r.outcome_col,
            "correlation": r.correlation,
            "estimated_slope": r.estimated_slope,
            "r_squared": r.r_squared,
            "evidence_level": r.evidence_level,
            "caveat": r.caveat,
            "results": r.results_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/explore", status_code=status.HTTP_201_CREATED)
def explore_causal_relationship(
    payload: CausalExploreIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    pairs = []
    for row in records:
        try:
            x = float(row.get(payload.treatment_col))
            y = float(row.get(payload.outcome_col))
            if np.isfinite(x) and np.isfinite(y):
                pairs.append((x, y))
        except (TypeError, ValueError):
            continue

    if len(pairs) < 5:
        raise HTTPException(status_code=400, detail="At least 5 numeric paired observations are required.")

    xs = np.array([p[0] for p in pairs], dtype=float)
    ys = np.array([p[1] for p in pairs], dtype=float)
    if np.std(xs) == 0 or np.std(ys) == 0:
        raise HTTPException(status_code=400, detail="Selected columns must have non-zero variance.")

    reg = stats.linregress(xs, ys)
    mean_x = float(np.mean(xs))
    mean_y = float(np.mean(ys))
    scenarios = []
    for d in payload.what_if_deltas_pct:
        new_x = mean_x * (1.0 + d / 100.0)
        est_y = float(reg.intercept + reg.slope * new_x)
        scenarios.append({
            "delta_pct": d,
            "assumed_treatment": round(new_x, 2),
            "estimated_outcome": round(est_y, 2),
            "outcome_change_pct": round(((est_y - mean_y) / abs(mean_y)) * 100.0, 2) if mean_y else 0.0,
        })

    r2 = float(reg.rvalue ** 2)
    results = {
        "observations": len(pairs),
        "p_value": round(float(reg.pvalue), 6),
        "std_err": round(float(reg.stderr), 6),
        "mean_treatment": round(mean_x, 2),
        "mean_outcome": round(mean_y, 2),
        "what_if_scenarios": scenarios,
        "uncertainty_note": f"95% slope margin approx ±{round(1.96 * float(reg.stderr), 4)}",
    }
    rec = CausalAnalysisRun(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        name=payload.name,
        treatment_col=payload.treatment_col,
        outcome_col=payload.outcome_col,
        correlation=round(float(reg.rvalue), 4),
        estimated_slope=round(float(reg.slope), 4),
        r_squared=round(r2, 4),
        evidence_level="observational_correlation",
        caveat=_CAUSAL_CAVEAT,
        results_json=results,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "name": rec.name,
        "correlation": rec.correlation,
        "estimated_slope": rec.estimated_slope,
        "r_squared": rec.r_squared,
        "evidence_level": rec.evidence_level,
        "caveat": rec.caveat,
        "results": rec.results_json,
    }


@router.post("/optimize")
def optimize_allocation(
    payload: OptimizeIn,
    current_user: User = Depends(require_permission("analytics:run")),
):
    """Constraint-based integer grid optimizer for two-lever resource allocation."""
    max_a = min(payload.max_total_units, int(payload.budget // payload.unit_cost_a))
    best = {"units_a": 0, "units_b": 0, "total_cost": 0.0, "estimated_return": -1.0}
    feasible_count = 0

    for a in range(payload.min_a, max_a + 1):
        rem_budget = payload.budget - a * payload.unit_cost_a
        if rem_budget < 0:
            continue
        max_b = min(payload.max_total_units - a, int(rem_budget // payload.unit_cost_b))
        if max_b < payload.min_b:
            continue
        feasible_count += 1
        ret = a * payload.unit_return_a + max_b * payload.unit_return_b
        if ret > best["estimated_return"]:
            best = {
                "units_a": a,
                "units_b": max_b,
                "total_cost": round(a * payload.unit_cost_a + max_b * payload.unit_cost_b, 2),
                "estimated_return": round(ret, 2),
            }

    if feasible_count == 0:
        raise HTTPException(status_code=400, detail="No feasible allocation satisfies the budget and minimum constraints.")

    return {
        "optimal_allocation": best,
        "budget_utilization_pct": round((best["total_cost"] / payload.budget) * 100.0, 2),
        "feasible_candidates_evaluated": feasible_count,
        "assumption_note": "Assumes constant linear unit costs and returns; verify capacity and diminishing returns before committing resources.",
    }

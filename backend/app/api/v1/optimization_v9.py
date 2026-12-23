"""Operations Optimization API (v9.0).

Configurable multi-variable linear programming (scipy.optimize.linprog / HiGHS)
for budget, inventory, workforce, and resource allocation with explicit
constraints, feasibility checking, and transparent explanations.
"""

from __future__ import annotations

from typing import List

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from scipy.optimize import linprog
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import OptimizationRun, User

router = APIRouter(prefix="/optimization", tags=["Operations Optimization"])


class ConstraintIn(BaseModel):
    coefficients: List[float] = Field(min_length=1)
    rhs: float


class VariableIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    objective_coeff: float
    lower_bound: float = 0.0
    upper_bound: float = 1000.0


class OptimizeLPIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    domain: str = Field(default="budget", pattern="^(budget|inventory|workforce|resource)$")
    objective_type: str = Field(default="maximize", pattern="^(maximize|minimize)$")
    variables: List[VariableIn] = Field(min_length=1, max_length=20)
    constraints: List[ConstraintIn] = Field(default=[], max_length=20)


@router.get("/runs")
def list_optimization_runs(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(OptimizationRun).filter(OptimizationRun.org_id == current_user.org_id).order_by(OptimizationRun.id.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "domain": r.domain,
            "objective_type": r.objective_type,
            "feasible": r.feasible,
            "optimal_value": r.optimal_value,
            "solution": r.solution_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/solve", status_code=status.HTTP_201_CREATED)
def solve_lp_optimization(
    payload: OptimizeLPIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    n = len(payload.variables)
    for c in payload.constraints:
        if len(c.coefficients) != n:
            raise HTTPException(status_code=400, detail=f"Each constraint must have exactly {n} coefficients.")

    c_vec = np.array([v.objective_coeff for v in payload.variables], dtype=float)
    if payload.objective_type == "maximize":
        c_vec = -c_vec

    a_ub = np.array([c.coefficients for c in payload.constraints], dtype=float) if payload.constraints else None
    b_ub = np.array([c.rhs for c in payload.constraints], dtype=float) if payload.constraints else None
    bounds = [(v.lower_bound, v.upper_bound) for v in payload.variables]

    res = linprog(c=c_vec, A_ub=a_ub, b_ub=b_ub, bounds=bounds, method="highs")
    feasible = bool(res.success)
    opt_val = None
    allocations = {}
    if feasible:
        opt_val = round(float(-res.fun if payload.objective_type == "maximize" else res.fun), 3)
        allocations = {v.name: round(float(val), 3) for v, val in zip(payload.variables, res.x)}
        explanation = f"Optimal {payload.objective_type} solution found using HiGHS LP solver (value={opt_val})."
    else:
        explanation = f"No feasible solution satisfies the configured bounds and constraints: {res.message}"

    solution = {
        "allocations": allocations,
        "status_message": res.message,
        "explanation": explanation + " Assumes linear objective and constraints.",
    }
    rec = OptimizationRun(
        org_id=current_user.org_id,
        name=payload.name,
        domain=payload.domain,
        objective_type=payload.objective_type,
        feasible=feasible,
        optimal_value=opt_val,
        inputs_json=payload.model_dump(),
        solution_json=solution,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "name": rec.name,
        "domain": rec.domain,
        "feasible": feasible,
        "optimal_value": opt_val,
        "solution": solution,
    }

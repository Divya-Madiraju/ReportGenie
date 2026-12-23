"""Business Experimentation (A/B Testing) API (v9.0).

Lifecycle management, control vs treatment observations, Welch's two-sample
t-test, 95% confidence interval for the mean difference, minimum sample-size
validation, and honest significance reporting (never claims significance without
sufficient sample size and p < alpha).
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
from app.models import BusinessExperiment, User

router = APIRouter(prefix="/experiments", tags=["Business Experimentation"])


class ExperimentCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    hypothesis: str = ""
    metric_name: str = "conversion_value"
    min_sample_size: int = Field(default=10, ge=5, le=10000)
    alpha: float = Field(default=0.05, gt=0.001, lt=0.25)


class ObservationsIn(BaseModel):
    control_values: List[float] = Field(min_length=1, max_length=5000)
    treatment_values: List[float] = Field(min_length=1, max_length=5000)


def _analyze(ctrl: List[float], trt: List[float], min_n: int, alpha: float) -> dict:
    a = np.array(ctrl, dtype=float)
    b = np.array(trt, dtype=float)
    sample_ok = len(a) >= min_n and len(b) >= min_n
    mean_c = float(np.mean(a))
    mean_t = float(np.mean(b))
    diff = mean_t - mean_c
    lift_pct = ((diff / abs(mean_c)) * 100.0) if mean_c != 0 else 0.0

    if len(a) < 2 or len(b) < 2:
        return {
            "sample_size_control": len(a),
            "sample_size_treatment": len(b),
            "sample_size_sufficient": False,
            "mean_control": round(mean_c, 4),
            "mean_treatment": round(mean_t, 4),
            "diff": round(diff, 4),
            "lift_pct": round(lift_pct, 2),
            "p_value": None,
            "ci_95": None,
            "statistically_significant": False,
            "conclusion": "Insufficient observations to run Welch's t-test.",
        }

    t_stat, p_val = stats.ttest_ind(b, a, equal_var=False)
    se = float(np.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)))
    df_num = (np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)) ** 2
    df_den = ((np.var(a, ddof=1) / len(a)) ** 2) / (len(a) - 1) + ((np.var(b, ddof=1) / len(b)) ** 2) / (len(b) - 1)
    dof = float(df_num / df_den) if df_den > 0 else float(len(a) + len(b) - 2)
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, dof)) if dof > 0 else 1.96
    ci_low, ci_high = diff - t_crit * se, diff + t_crit * se
    sig = bool(sample_ok and np.isfinite(p_val) and float(p_val) < alpha)

    if not sample_ok:
        conclusion = f"Sample size insufficient (need >= {min_n} per arm); do NOT claim statistical significance."
    elif sig:
        direction = "positive" if diff > 0 else "negative"
        conclusion = f"Statistically significant {direction} difference detected (p={float(p_val):.4g} < alpha={alpha})."
    else:
        conclusion = f"No statistically significant difference at alpha={alpha} (p={float(p_val):.4g})."

    return {
        "sample_size_control": len(a),
        "sample_size_treatment": len(b),
        "sample_size_sufficient": sample_ok,
        "mean_control": round(mean_c, 4),
        "mean_treatment": round(mean_t, 4),
        "diff": round(diff, 4),
        "lift_pct": round(lift_pct, 2),
        "t_statistic": round(float(t_stat), 4) if np.isfinite(t_stat) else 0.0,
        "p_value": round(float(p_val), 6) if np.isfinite(p_val) else 1.0,
        "ci_95": [round(ci_low, 4), round(ci_high, 4)],
        "alpha": alpha,
        "statistically_significant": sig,
        "conclusion": conclusion,
    }


def _serialize(e: BusinessExperiment) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "hypothesis": e.hypothesis,
        "metric_name": e.metric_name,
        "status": e.status,
        "min_sample_size": e.min_sample_size,
        "alpha": e.alpha,
        "control_count": len(e.control_values_json or []),
        "treatment_count": len(e.treatment_values_json or []),
        "analysis": e.analysis_json,
        "owner_email": e.owner_email,
        "created_at": e.created_at,
    }


@router.get("")
def list_experiments(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(BusinessExperiment).filter(BusinessExperiment.org_id == current_user.org_id).order_by(BusinessExperiment.id.desc()).all()
    return [_serialize(e) for e in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_experiment(
    payload: ExperimentCreateIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    exp = BusinessExperiment(
        org_id=current_user.org_id,
        name=payload.name,
        hypothesis=payload.hypothesis,
        metric_name=payload.metric_name,
        status="draft",
        min_sample_size=payload.min_sample_size,
        alpha=payload.alpha,
        owner_email=current_user.email,
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return _serialize(exp)


@router.post("/{exp_id}/observations")
def submit_observations(
    exp_id: int,
    payload: ObservationsIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    exp = db.query(BusinessExperiment).filter(BusinessExperiment.id == exp_id, BusinessExperiment.org_id == current_user.org_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    ctrl = list(exp.control_values_json or []) + payload.control_values
    trt = list(exp.treatment_values_json or []) + payload.treatment_values
    exp.control_values_json = ctrl
    exp.treatment_values_json = trt
    exp.status = "running"
    exp.analysis_json = _analyze(ctrl, trt, exp.min_sample_size, exp.alpha)
    db.commit()
    return _serialize(exp)


@router.post("/{exp_id}/conclude")
def conclude_experiment(
    exp_id: int,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    exp = db.query(BusinessExperiment).filter(BusinessExperiment.id == exp_id, BusinessExperiment.org_id == current_user.org_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    if exp.control_values_json and exp.treatment_values_json:
        exp.analysis_json = _analyze(exp.control_values_json, exp.treatment_values_json, exp.min_sample_size, exp.alpha)
    exp.status = "concluded"
    db.commit()
    return _serialize(exp)

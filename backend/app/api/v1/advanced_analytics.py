"""Advanced Business Analytics API (correlation, regression, decomposition, variance, scenarios, RCA, benchmarks)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, User
from app.services.advanced_analytics import (
    compute_correlation_matrix,
    compute_kpi_benchmark,
    compute_root_cause_attribution,
    compute_trend_decomposition,
    compute_variance_analysis,
    run_regression_analysis,
    run_scenario_sensitivity,
)
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/analytics-v2", tags=["Advanced Business Analytics"])


class RegressionReq(BaseModel):
    dataset_id: int
    target: str
    features: List[str]


class VarianceReq(BaseModel):
    dataset_id: int
    actual_col: str
    budget_col: str
    dimension_col: str = ""


class ScenarioReq(BaseModel):
    dataset_id: int
    metric_col: str
    shocks_pct: List[float] = [-20, -10, -5, 0, 5, 10, 20]


class RCAReq(BaseModel):
    dataset_id: int
    metric_col: str
    dimension_col: str


class BenchmarkReq(BaseModel):
    dataset_id: int
    metric_col: str
    target_value: float


def _load(db: Session, ds_id: int, org_id: int):
    ds = db.query(Dataset).filter(Dataset.id == ds_id, Dataset.org_id == org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return load_dataset_records(db, ds)


@router.get("/correlation/{dataset_id}")
def correlation(dataset_id: int, method: str = "pearson", current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    return compute_correlation_matrix(_load(db, dataset_id, current_user.org_id), method)


@router.post("/regression")
def regression(payload: RegressionReq, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    try:
        return run_regression_analysis(_load(db, payload.dataset_id, current_user.org_id), payload.target, payload.features)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/decompose/{dataset_id}")
def decompose(dataset_id: int, metric: str, window: int = 4, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    try:
        return compute_trend_decomposition(_load(db, dataset_id, current_user.org_id), metric, window)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/variance")
def variance(payload: VarianceReq, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    try:
        return compute_variance_analysis(_load(db, payload.dataset_id, current_user.org_id), payload.actual_col, payload.budget_col, payload.dimension_col)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/scenario")
def scenario(payload: ScenarioReq, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    try:
        return run_scenario_sensitivity(_load(db, payload.dataset_id, current_user.org_id), payload.metric_col, payload.shocks_pct)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/root-cause")
def root_cause(payload: RCAReq, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    try:
        return compute_root_cause_attribution(_load(db, payload.dataset_id, current_user.org_id), payload.metric_col, payload.dimension_col)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/benchmark")
def benchmark(payload: BenchmarkReq, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    try:
        return compute_kpi_benchmark(_load(db, payload.dataset_id, current_user.org_id), payload.metric_col, payload.target_value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

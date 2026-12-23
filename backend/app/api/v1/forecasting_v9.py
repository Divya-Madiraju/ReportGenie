"""Advanced Time-Series Forecasting & Backtesting API (v9.0).

Supports Ridge trend and exponential smoothing with missing-value imputation,
holdout backtesting (MAE & RMSE), 95% prediction intervals, and forecast
comparisons. Clearly distinguishes forecasts from observed historical values.
"""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, ForecastBacktestRun, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/forecasting-v9", tags=["Advanced Forecasting"])


class ForecastIn(BaseModel):
    dataset_id: int
    metric_col: str
    method: str = Field(default="ridge_trend", pattern="^(ridge_trend|exp_smoothing)$")
    horizon: int = Field(default=6, ge=1, le=24)
    holdout: int = Field(default=3, ge=1, le=12)
    confidence_z: float = Field(default=1.96, ge=1.0, le=3.0)


def _fit_predict(series: np.ndarray, steps: int, method: str) -> np.ndarray:
    if method == "exp_smoothing":
        alpha = 0.35
        level = float(series[0])
        for v in series[1:]:
            level = alpha * float(v) + (1.0 - alpha) * level
        trend = (float(series[-1]) - float(series[max(0, len(series) - 4)])) / max(1, min(3, len(series) - 1))
        return np.array([level + trend * (i + 1) for i in range(steps)], dtype=float)
    x_tr = np.arange(len(series), dtype=float).reshape(-1, 1)
    model = Ridge(alpha=1.0).fit(x_tr, series)
    x_fut = np.arange(len(series), len(series) + steps, dtype=float).reshape(-1, 1)
    return model.predict(x_fut)


@router.get("/runs")
def list_forecast_runs(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ForecastBacktestRun).filter(ForecastBacktestRun.org_id == current_user.org_id).order_by(ForecastBacktestRun.id.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "metric_col": r.metric_col,
            "method": r.method,
            "horizon": r.horizon,
            "mae": r.mae,
            "rmse": r.rmse,
            "missing_imputed": r.missing_imputed,
            "is_forecast_estimate": True,
            "results": r.results_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/backtest", status_code=status.HTTP_201_CREATED)
def run_forecast_backtest(
    payload: ForecastIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    if not records:
        raise HTTPException(status_code=400, detail="Dataset contains no records.")

    df = pd.DataFrame(records)
    if payload.metric_col not in df.columns:
        raise HTTPException(status_code=400, detail=f"Column '{payload.metric_col}' not found.")

    raw_series = pd.to_numeric(df[payload.metric_col], errors="coerce")
    missing_cnt = int(raw_series.isna().sum())
    clean = raw_series.interpolate(method="linear").bfill().ffill().to_numpy(dtype=float)
    if len(clean) < payload.holdout + 4:
        raise HTTPException(status_code=400, detail="Not enough numeric observations for backtesting.")

    train, test = clean[: -payload.holdout], clean[-payload.holdout :]
    bt_pred = _fit_predict(train, payload.holdout, payload.method)
    mae = float(mean_absolute_error(test, bt_pred))
    rmse = float(np.sqrt(mean_squared_error(test, bt_pred)))
    resid_std = float(np.std(test - bt_pred)) if len(test) > 1 else max(rmse, 1e-6)

    fut_pred = _fit_predict(clean, payload.horizon, payload.method)
    forecast_points: List[dict] = []
    for i, val in enumerate(fut_pred):
        margin = payload.confidence_z * resid_std * np.sqrt(1.0 + i * 0.12)
        forecast_points.append({
            "step": i + 1,
            "name": f"F+{i + 1}",
            "value": round(float(val), 2),
            "lower": round(float(val - margin), 2),
            "upper": round(float(val + margin), 2),
            "is_forecast": True,
        })

    results = {
        "label": "FORECAST ESTIMATE — NOT OBSERVED ACTUALS",
        "observations_used": len(clean),
        "holdout_actuals": [round(float(v), 2) for v in test],
        "holdout_predictions": [round(float(v), 2) for v in bt_pred],
        "forecast": forecast_points,
        "confidence_z": payload.confidence_z,
    }
    rec = ForecastBacktestRun(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        metric_col=payload.metric_col,
        method=payload.method,
        horizon=payload.horizon,
        mae=round(mae, 3),
        rmse=round(rmse, 3),
        missing_imputed=missing_cnt,
        is_forecast_estimate=True,
        results_json=results,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "dataset_id": ds.id,
        "metric_col": rec.metric_col,
        "method": rec.method,
        "mae": rec.mae,
        "rmse": rec.rmse,
        "missing_imputed": rec.missing_imputed,
        "is_forecast_estimate": True,
        "results": results,
    }


@router.get("/compare")
def compare_forecasts(
    ids: str,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    id_list = [int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
    if not id_list:
        raise HTTPException(status_code=400, detail="Provide comma-separated forecast run IDs.")
    rows = db.query(ForecastBacktestRun).filter(ForecastBacktestRun.org_id == current_user.org_id, ForecastBacktestRun.id.in_(id_list)).all()
    ranked = sorted(rows, key=lambda r: r.rmse)
    return {
        "best_by_rmse_id": ranked[0].id if ranked else None,
        "runs": [{"id": r.id, "method": r.method, "metric_col": r.metric_col, "mae": r.mae, "rmse": r.rmse, "horizon": r.horizon} for r in ranked],
    }

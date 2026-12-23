"""Predictive Business Risk Scoring API (v10 final sprint).

Combines existing Data Quality score, Data Contract status, Forecast backtest
RMSE/MAE, active Intelligent Alerts, and Financial margin into an explainable
0–100 composite risk score with traceable factor contributions.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import (
    DataContract,
    DataQualitySnapshot,
    Dataset,
    FinancialSnapshot,
    ForecastBacktestRun,
    IntelligentAlert,
    User,
)

router = APIRouter(prefix="/business-risk", tags=["Predictive Business Risk"])


@router.get("/assess/{dataset_id}")
def assess_business_risk(
    dataset_id: int,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    oid = current_user.org_id
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == oid).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    factors = []
    score = 0.0

    # 1. Data quality risk
    dq_snap = (
        db.query(DataQualitySnapshot)
        .filter(DataQualitySnapshot.org_id == oid, DataQualitySnapshot.dataset_id == ds.id)
        .order_by(DataQualitySnapshot.id.desc())
        .first()
    )
    dq_score = dq_snap.overall_score if dq_snap else (ds.quality_score or 100.0)
    dq_penalty = round(max(0.0, (100.0 - dq_score) * 0.6), 2)
    score += dq_penalty
    factors.append({"factor": "data_quality", "metric": f"{dq_score}%", "risk_points": dq_penalty})

    # 2. Contract governance risk
    contracts = db.query(DataContract).filter(DataContract.org_id == oid, DataContract.dataset_id == ds.id).all()
    breaking = sum(1 for c in contracts if c.has_breaking_change and c.status != "published")
    contract_penalty = min(25.0, breaking * 12.5)
    score += contract_penalty
    factors.append({"factor": "contract_stability", "metric": f"{breaking} pending breaking change(s)", "risk_points": contract_penalty})

    # 3. Forecast volatility / error risk
    fc = (
        db.query(ForecastBacktestRun)
        .filter(ForecastBacktestRun.org_id == oid, ForecastBacktestRun.dataset_id == ds.id)
        .order_by(ForecastBacktestRun.id.desc())
        .first()
    )
    fc_penalty = 0.0
    fc_metric = "no backtest"
    if fc:
        fc_metric = f"RMSE={fc.rmse}"
        fc_penalty = min(20.0, round(fc.rmse * 0.05, 2))
    score += fc_penalty
    factors.append({"factor": "forecast_error", "metric": fc_metric, "risk_points": fc_penalty})

    # 4. Operational alert risk
    open_alerts = db.query(IntelligentAlert).filter(IntelligentAlert.org_id == oid, IntelligentAlert.status == "open").count()
    alert_penalty = min(20.0, open_alerts * 5.0)
    score += alert_penalty
    factors.append({"factor": "open_alerts", "metric": f"{open_alerts} open", "risk_points": alert_penalty})

    # 5. Financial margin pressure
    fin = (
        db.query(FinancialSnapshot)
        .filter(FinancialSnapshot.org_id == oid, FinancialSnapshot.dataset_id == ds.id)
        .order_by(FinancialSnapshot.id.desc())
        .first()
    )
    fin_penalty = 0.0
    fin_metric = "no financial snapshot"
    if fin:
        fin_metric = f"margin={fin.margin_pct}%"
        if fin.margin_pct < 0:
            fin_penalty = 20.0
        elif fin.margin_pct < 10:
            fin_penalty = 10.0
    score += fin_penalty
    factors.append({"factor": "financial_margin", "metric": fin_metric, "risk_points": fin_penalty})

    total = round(min(100.0, score), 2)
    level = "critical" if total >= 70 else ("high" if total >= 45 else ("medium" if total >= 20 else "low"))
    return {
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        "composite_risk_score": total,
        "risk_level": level,
        "factors": factors,
        "notice": "Composite heuristic risk indicator derived from observed org metadata; review underlying metrics before acting.",
    }

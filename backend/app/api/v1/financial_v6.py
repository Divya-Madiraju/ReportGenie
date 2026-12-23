"""Enterprise Financial Intelligence API (v6.0): P&L, budget vs actual, cash flow, margins & scenarios."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, FinancialSnapshot, User
from app.services.advanced_analytics import compute_variance_analysis, run_scenario_sensitivity
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/financial", tags=["Financial Intelligence"])


class FinancialAnalyzeIn(BaseModel):
    dataset_id: int
    revenue_col: str = "revenue"
    expense_col: str = "expense"
    budget_col: str = "budget"
    dimension_col: str = "department"
    save_snapshot: bool = True
    name: str = "FY Financial Summary"


@router.post("/analyze")
def analyze_financials(payload: FinancialAnalyzeIn, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    if not records:
        raise HTTPException(status_code=400, detail="Dataset has no records.")
    df = pd.DataFrame(records)
    rev = float(pd.to_numeric(df[payload.revenue_col], errors="coerce").fillna(0).sum()) if payload.revenue_col in df.columns else 0.0
    exp = float(pd.to_numeric(df[payload.expense_col], errors="coerce").fillna(0).sum()) if payload.expense_col in df.columns else 0.0
    profit = rev - exp
    margin = (profit / rev * 100.0) if rev else 0.0

    variance = None
    if payload.revenue_col in df.columns and payload.budget_col in df.columns:
        variance = compute_variance_analysis(records, payload.revenue_col, payload.budget_col, payload.dimension_col)
    scenarios = None
    if payload.revenue_col in df.columns:
        scenarios = run_scenario_sensitivity(records, payload.revenue_col, [-15, -5, 0, 5, 15])

    result = {
        "dataset_name": ds.name,
        "total_revenue": round(rev, 2),
        "total_expense": round(exp, 2),
        "net_profit": round(profit, 2),
        "profit_margin_pct": round(margin, 2),
        "variance": variance,
        "scenarios": scenarios,
        "notice": "Scenario projections are analytical estimates, not verified audited financial records.",
    }
    if payload.save_snapshot:
        snap = FinancialSnapshot(
            org_id=current_user.org_id, dataset_id=ds.id, name=payload.name,
            total_revenue=result["total_revenue"], total_expense=result["total_expense"],
            net_profit=result["net_profit"], margin_pct=result["profit_margin_pct"],
            is_estimate=False, details_json={"variance_total": variance["total_variance"] if variance else 0},
        )
        db.add(snap)
        db.commit()
        result["snapshot_id"] = snap.id
    return result


@router.get("/snapshots")
def list_snapshots(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(FinancialSnapshot).filter(FinancialSnapshot.org_id == current_user.org_id).order_by(FinancialSnapshot.created_at.desc()).limit(50).all()
    return [
        {"id": s.id, "name": s.name, "total_revenue": s.total_revenue, "total_expense": s.total_expense, "net_profit": s.net_profit, "margin_pct": s.margin_pct, "created_at": s.created_at}
        for s in rows
    ]

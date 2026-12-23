"""Customer Cohort, Retention & LTV Intelligence API (v10 final sprint).

Deterministic cohort retention summary, simple churn-risk indicator, and
explicitly assumed customer lifetime value (LTV) estimates.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/customer-intel", tags=["Customer & Cohort Intelligence"])


class CohortIn(BaseModel):
    dataset_id: int
    customer_col: str = "customer_id"
    cohort_col: str = "cohort"
    active_period_col: str = "period"
    revenue_col: str = "revenue"
    assumed_margin_pct: float = Field(default=60.0, gt=1.0, le=100.0)
    assumed_retention_periods: float = Field(default=6.0, gt=0.5, le=60.0)


@router.post("/cohorts")
def analyze_customer_cohorts(
    payload: CohortIn,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    if not records:
        raise HTTPException(status_code=400, detail="Dataset has no records.")

    cohorts: dict[str, set[str]] = defaultdict(set)
    period_activity: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    customer_rev: dict[str, float] = defaultdict(float)

    for row in records:
        cust = str(row.get(payload.customer_col, "")).strip()
        if not cust:
            continue
        coh = str(row.get(payload.cohort_col, "default"))
        per = str(row.get(payload.active_period_col, "P1"))
        cohorts[coh].add(cust)
        period_activity[coh][per].add(cust)
        try:
            customer_rev[cust] += float(row.get(payload.revenue_col, 0) or 0)
        except (TypeError, ValueError):
            pass

    if not cohorts:
        raise HTTPException(status_code=400, detail=f"Column '{payload.customer_col}' produced no customer identifiers.")

    matrix = []
    for coh in sorted(cohorts.keys()):
        base = len(cohorts[coh])
        retention = {
            per: round((len(members) / max(1, base)) * 100.0, 2)
            for per, members in sorted(period_activity[coh].items())
        }
        matrix.append({"cohort": coh, "size": base, "retention_pct_by_period": retention})

    revs = list(customer_rev.values())
    avg_rev = (sum(revs) / len(revs)) if revs else 0.0
    ltv = avg_rev * (payload.assumed_margin_pct / 100.0) * payload.assumed_retention_periods
    return {
        "dataset_id": ds.id,
        "unique_customers": len(customer_rev),
        "cohort_matrix": matrix,
        "avg_revenue_per_customer": round(avg_rev, 2),
        "estimated_ltv": round(ltv, 2),
        "assumptions": {
            "is_estimate": True,
            "margin_pct": payload.assumed_margin_pct,
            "retention_periods": payload.assumed_retention_periods,
            "note": "LTV uses avg_revenue_per_customer × margin × expected_periods; replace with observed survival curves when available.",
        },
    }

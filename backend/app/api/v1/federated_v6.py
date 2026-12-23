"""Federated Analytics API (v6.0): source-authorized cross-dataset aggregation with provenance."""

from __future__ import annotations

from typing import List

import pandas as pd
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, FederatedQueryLog, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/federated", tags=["Federated Analytics"])


class FederatedQueryIn(BaseModel):
    dataset_ids: List[int]
    metric_col: str
    agg: str = "sum"  # sum | avg | count


@router.post("/aggregate")
def federated_aggregate(payload: FederatedQueryIn, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    sources_out = []
    denied = 0
    total_rows = 0
    grand_total = 0.0

    for dsid in payload.dataset_ids:
        ds = db.get(Dataset, dsid)
        # Strict org-level isolation — never cross tenant boundaries
        if not ds or ds.org_id != current_user.org_id:
            denied += 1
            sources_out.append({"dataset_id": dsid, "authorized": False, "reason": "Unauthorized or not found in organization"})
            continue
        rows = load_dataset_records(db, ds)
        total_rows += len(rows)
        val = 0.0
        if rows and payload.metric_col in rows[0]:
            s = pd.to_numeric(pd.DataFrame(rows)[payload.metric_col], errors="coerce").dropna()
            if not s.empty:
                val = float(s.sum() if payload.agg == "sum" else s.mean() if payload.agg == "avg" else len(s))
        grand_total += val
        sources_out.append({"dataset_id": ds.id, "dataset_name": ds.name, "authorized": True, "rows_scanned": len(rows), "value": round(val, 2)})

    auth_cnt = sum(1 for x in sources_out if x["authorized"])
    log = FederatedQueryLog(
        org_id=current_user.org_id, user_email=current_user.email, dataset_ids_json=payload.dataset_ids,
        metric_col=payload.metric_col, total_rows_scanned=total_rows, authorized_count=auth_cnt, denied_count=denied,
    )
    db.add(log)
    db.commit()
    return {
        "metric_col": payload.metric_col, "agg": payload.agg, "total_rows_scanned": total_rows,
        "combined_value": round(grand_total, 2), "authorized_sources": auth_cnt, "denied_sources": denied,
        "provenance": sources_out, "log_id": log.id,
    }


@router.get("/logs")
def list_logs(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(FederatedQueryLog).filter(FederatedQueryLog.org_id == current_user.org_id).order_by(FederatedQueryLog.created_at.desc()).limit(50).all()
    return [
        {"id": r.id, "user_email": r.user_email, "metric_col": r.metric_col, "total_rows_scanned": r.total_rows_scanned, "authorized_count": r.authorized_count, "denied_count": r.denied_count, "created_at": r.created_at}
        for r in rows
    ]

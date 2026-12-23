"""Predictive Segmentation (K-Means) & AI Dashboard Recommendations API (v5.0)."""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import DashboardRecommendation, Dataset, SegmentationRun, User
from app.services.ai_v2_engine import recommend_charts
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/predictive-v5", tags=["Predictive Segmentation & Dashboard AI"])


class SegmentReq(BaseModel):
    dataset_id: int
    features: List[str] = []
    n_clusters: int = Field(default=3, ge=2, le=8)


@router.post("/segment", status_code=status.HTTP_201_CREATED)
def run_segmentation(payload: SegmentReq, current_user: User = Depends(require_permission("analytics:run")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    if len(records) < payload.n_clusters + 2:
        raise HTTPException(status_code=400, detail="Insufficient records for clustering.")

    df = pd.DataFrame(records)
    feats = [f for f in payload.features if f in df.columns]
    if not feats:
        feats = [c for c in df.columns if pd.to_numeric(df[c], errors="coerce").notna().mean() >= 0.8][:4]
    if not feats:
        raise HTTPException(status_code=400, detail="No numeric columns available for segmentation.")

    num_df = df[feats].apply(pd.to_numeric, errors="coerce").dropna()
    if len(num_df) < payload.n_clusters + 2:
        raise HTTPException(status_code=400, detail="Not enough complete numeric rows.")
    k = min(payload.n_clusters, len(num_df) - 1)
    scaled = StandardScaler().fit_transform(num_df.values)
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = km.fit_predict(scaled)
    sil = float(silhouette_score(scaled, labels)) if len(set(labels)) > 1 else 0.0

    num_df = num_df.copy()
    num_df["_cluster"] = labels
    clusters = []
    for cid in range(k):
        sub = num_df[num_df["_cluster"] == cid]
        clusters.append({
            "cluster_id": cid,
            "size": int(len(sub)),
            "share_pct": round(len(sub) / len(num_df) * 100.0, 1),
            "means": {f: round(float(sub[f].mean()), 2) for f in feats},
        })

    run = SegmentationRun(
        org_id=current_user.org_id, dataset_id=ds.id, features_json=feats,
        n_clusters=k, silhouette_score=round(sil, 4), clusters_json=clusters,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"id": run.id, "features": feats, "n_clusters": k, "silhouette_score": run.silhouette_score, "clusters": clusters}


@router.post("/dashboard-recommendations/{dataset_id}")
def generate_dashboard_recs(dataset_id: int, current_user: User = Depends(require_permission("dashboards:write")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    recs = recommend_charts(load_dataset_records(db, ds))
    widgets = [
        {"title": f"{r['y_axis']} by {r['x_axis']}", "widget_type": r["chart_type"], "config": {"x_axis": r["x_axis"], "y_axis": r["y_axis"]}}
        for r in recs
    ]
    rec = DashboardRecommendation(
        org_id=current_user.org_id, dataset_id=ds.id,
        title=f"Recommended Dashboard for {ds.name}",
        rationale=" ".join(r["rationale"] for r in recs) or "Baseline overview layout recommended.",
        widgets_json=widgets,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "title": rec.title, "rationale": rec.rationale, "widgets": widgets}

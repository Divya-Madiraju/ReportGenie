"""Autonomous Data Quality & Observability API (v8.0).

Extends existing quality_engine.compute_dataset_profile, IncidentRecord,
Notification, and LineageEdge without creating a duplicate observability system.
Provides historical quality snapshots, statistical z-score anomaly detection,
auto-created DQ incidents, root-cause hints from lineage/version changes, and
scorecard trend analytics.
"""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import (
    DataQualitySnapshot,
    Dataset,
    DatasetVersion,
    IncidentRecord,
    LineageEdge,
    Notification,
    User,
)
from app.services.ingestion_engine import load_dataset_records
from app.services.quality_engine import compute_dataset_profile

router = APIRouter(prefix="/dq-observatory", tags=["Data Quality Observatory"])


class ObserveIn(BaseModel):
    dataset_id: int
    threshold_score: float = Field(default=80.0, ge=10.0, le=100.0)
    auto_create_incident: bool = True


@router.get("/scorecards")
def quality_scorecards(
    current_user: User = Depends(require_permission("quality:read")),
    db: Session = Depends(get_db),
):
    datasets = db.query(Dataset).filter(Dataset.org_id == current_user.org_id).all()
    cards = []
    for ds in datasets:
        snaps = (
            db.query(DataQualitySnapshot)
            .filter(DataQualitySnapshot.org_id == current_user.org_id, DataQualitySnapshot.dataset_id == ds.id)
            .order_by(DataQualitySnapshot.id.desc())
            .limit(5)
            .all()
        )
        latest = snaps[0] if snaps else None
        delta = round(snaps[0].overall_score - snaps[1].overall_score, 2) if len(snaps) >= 2 else 0.0
        cards.append({
            "dataset_id": ds.id,
            "dataset_name": ds.name,
            "current_score": latest.overall_score if latest else ds.quality_score,
            "delta_vs_prev": delta,
            "anomaly_detected": latest.anomaly_detected if latest else False,
            "snapshot_count": len(snaps),
            "row_count": ds.row_count,
            "current_version": ds.current_version,
        })
    return cards


@router.get("/trends/{dataset_id}")
def quality_trends(
    dataset_id: int,
    current_user: User = Depends(require_permission("quality:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    rows = (
        db.query(DataQualitySnapshot)
        .filter(DataQualitySnapshot.org_id == current_user.org_id, DataQualitySnapshot.dataset_id == ds.id)
        .order_by(DataQualitySnapshot.id.asc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": f"#{r.id}",
            "value": r.overall_score,
            "overall_score": r.overall_score,
            "completeness": r.completeness,
            "uniqueness": r.uniqueness,
            "validity": r.validity,
            "freshness": r.freshness,
            "anomaly_detected": r.anomaly_detected,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/observe", status_code=status.HTTP_201_CREATED)
def run_observability_check(
    payload: ObserveIn,
    current_user: User = Depends(require_permission("quality:run")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    records = load_dataset_records(db, ds)
    prof = compute_dataset_profile(records, ds.last_refreshed_at)
    dims = prof["dimensions"]
    score = float(prof["overall_score"])

    prior = (
        db.query(DataQualitySnapshot)
        .filter(DataQualitySnapshot.org_id == current_user.org_id, DataQualitySnapshot.dataset_id == ds.id)
        .order_by(DataQualitySnapshot.id.desc())
        .limit(10)
        .all()
    )
    z_anomaly = False
    z_score = 0.0
    if len(prior) >= 3:
        hist = np.array([p.overall_score for p in prior], dtype=float)
        std = float(np.std(hist))
        mean = float(np.mean(hist))
        if std > 0.01:
            z_score = round((score - mean) / std, 2)
            z_anomaly = abs(z_score) >= 2.0 and score < mean

    anomaly = (score < payload.threshold_score) or z_anomaly
    snap = DataQualitySnapshot(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        overall_score=score,
        completeness=dims["completeness"],
        uniqueness=dims["uniqueness"],
        validity=dims["validity"],
        consistency=dims["consistency"],
        freshness=dims["freshness"],
        row_count=prof["row_count"],
        anomaly_detected=anomaly,
        threshold_score=payload.threshold_score,
        details_json={"z_score": z_score, "duplicate_rows": prof["duplicate_rows"]},
    )
    db.add(snap)
    ds.quality_score = score

    incident_id = None
    if anomaly and payload.auto_create_incident:
        inc = IncidentRecord(
            org_id=current_user.org_id,
            title=f"DQ Alert: {ds.name} ({score}%)",
            description=f"Quality dropped below threshold ({payload.threshold_score}%) or deviated statistically (z={z_score}).",
            severity="high" if score < 60 else "medium",
            source="dq_observatory",
        )
        db.add(inc)
        db.flush()
        incident_id = inc.id
        db.add(Notification(
            org_id=current_user.org_id,
            user_id=current_user.id,
            title=inc.title,
            message=inc.description,
            severity="warning",
            category="dq_alert",
            link="/dq-observatory",
        ))

    db.commit()
    db.refresh(snap)
    return {
        "id": snap.id,
        "dataset_id": ds.id,
        "overall_score": snap.overall_score,
        "dimensions": dims,
        "z_score": z_score,
        "anomaly_detected": anomaly,
        "incident_id": incident_id,
    }


@router.get("/root-cause/{dataset_id}")
def investigate_root_cause(
    dataset_id: int,
    current_user: User = Depends(require_permission("quality:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    edges = (
        db.query(LineageEdge)
        .filter(
            LineageEdge.org_id == current_user.org_id,
            (LineageEdge.downstream_id == str(ds.id)) | (LineageEdge.upstream_id == str(ds.id)),
        )
        .limit(25)
        .all()
    )
    versions = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == ds.id)
        .order_by(DatasetVersion.version.desc())
        .limit(5)
        .all()
    )
    incidents = (
        db.query(IncidentRecord)
        .filter(IncidentRecord.org_id == current_user.org_id, IncidentRecord.source == "dq_observatory")
        .order_by(IncidentRecord.id.desc())
        .limit(10)
        .all()
    )
    return {
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        "upstream_downstream_links": [
            {"source": f"{e.upstream_type}:{e.upstream_id}", "target": f"{e.downstream_type}:{e.downstream_id}", "relation": e.transformation or "flows_to"}
            for e in edges
        ],
        "recent_versions": [
            {"version": v.version, "row_count": v.row_count, "change_summary": v.change_summary, "created_at": v.created_at}
            for v in versions
        ],
        "recent_dq_incidents": [
            {"id": i.id, "title": i.title, "severity": i.severity, "status": i.status}
            for i in incidents
        ],
    }

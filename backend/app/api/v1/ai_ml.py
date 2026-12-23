"""AI/ML Analytics API: executive summaries, insights, anomaly detection, forecasting, predictions, and recommendations."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import (
    AnalyticsResult,
    AnomalyRecord,
    BusinessInsight,
    Dataset,
    DatasetSchema,
    ForecastResult,
    MLModel,
    MLModelVersion,
    User,
)
from app.services.ai_engine import (
    detect_anomalies,
    extract_business_insights,
    forecast_series,
    generate_executive_summary,
    recommend_reports,
    train_predictive_model,
)
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/ai", tags=["AI & Machine Learning"])


class AnomalyRequest(BaseModel):
    dataset_id: int
    metric_column: str
    method: str = "isolation_forest"


class ForecastRequest(BaseModel):
    dataset_id: int
    metric_column: str
    date_column: str = ""
    horizon: int = Field(default=6, ge=1, le=24)
    method: str = "holt_winters"


class TrainModelRequest(BaseModel):
    dataset_id: int
    name: str = Field(min_length=2, max_length=200)
    target_column: str


def _get_org_dataset(db: Session, dataset_id: int, org_id: int) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return ds


@router.post("/summarize/{dataset_id}")
def summarize_dataset(
    dataset_id: int,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = _get_org_dataset(db, dataset_id, current_user.org_id)
    records = load_dataset_records(db, ds)
    summary = generate_executive_summary(ds.name, records)
    db.add(AnalyticsResult(org_id=current_user.org_id, dataset_id=ds.id, analysis_type="executive_summary", title=f"Summary: {ds.name}", result_json=summary, created_by=current_user.id))
    db.commit()
    return summary


@router.post("/insights/{dataset_id}/generate")
def generate_insights(
    dataset_id: int,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = _get_org_dataset(db, dataset_id, current_user.org_id)
    records = load_dataset_records(db, ds)
    items = extract_business_insights(records)
    created = []
    for item in items:
        row = BusinessInsight(
            org_id=current_user.org_id,
            dataset_id=ds.id,
            category=item["category"],
            severity=item["severity"],
            title=item["title"],
            explanation=item["explanation"],
            evidence_json=item["evidence"],
        )
        db.add(row)
        db.flush()
        created.append({"id": row.id, **item})
    db.commit()
    return created


@router.get("/insights")
def list_insights(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(BusinessInsight).filter(BusinessInsight.org_id == current_user.org_id).order_by(BusinessInsight.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "category": r.category,
            "severity": r.severity,
            "title": r.title,
            "explanation": r.explanation,
            "evidence": r.evidence_json,
            "is_read": r.is_read,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/anomalies/detect")
def run_anomaly_detection(
    payload: AnomalyRequest,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = _get_org_dataset(db, payload.dataset_id, current_user.org_id)
    records = load_dataset_records(db, ds)
    try:
        found = detect_anomalies(records, payload.metric_column, payload.method)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    saved = []
    for a in found:
        row = AnomalyRecord(
            org_id=current_user.org_id,
            dataset_id=ds.id,
            metric_column=payload.metric_column,
            method=payload.method,
            record_index=a["record_index"],
            observed_value=a["observed_value"],
            expected_value=a["expected_value"],
            anomaly_score=a["anomaly_score"],
            severity=a["severity"],
            explanation=a["explanation"],
            context_json=a["context"],
        )
        db.add(row)
        db.flush()
        saved.append({"id": row.id, **a, "metric_column": payload.metric_column, "method": payload.method})
    db.commit()
    return {"dataset_id": ds.id, "method": payload.method, "anomalies_found": len(saved), "anomalies": saved}


@router.get("/anomalies")
def list_anomalies(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(AnomalyRecord).filter(AnomalyRecord.org_id == current_user.org_id).order_by(AnomalyRecord.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "metric_column": r.metric_column,
            "method": r.method,
            "observed_value": r.observed_value,
            "expected_value": r.expected_value,
            "anomaly_score": r.anomaly_score,
            "severity": r.severity,
            "explanation": r.explanation,
            "context": r.context_json,
            "is_acknowledged": r.is_acknowledged,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/anomalies/{anomaly_id}/acknowledge")
def acknowledge_anomaly(
    anomaly_id: int,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    row = db.query(AnomalyRecord).filter(AnomalyRecord.id == anomaly_id, AnomalyRecord.org_id == current_user.org_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Anomaly not found.")
    row.is_acknowledged = True
    db.commit()
    return {"id": row.id, "is_acknowledged": True}


@router.post("/forecast")
def run_forecast(
    payload: ForecastRequest,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = _get_org_dataset(db, payload.dataset_id, current_user.org_id)
    records = load_dataset_records(db, ds)
    try:
        res = forecast_series(records, payload.metric_column, payload.date_column, payload.horizon, payload.method)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    row = ForecastResult(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        metric_column=payload.metric_column,
        date_column=payload.date_column,
        horizon=payload.horizon,
        method=payload.method,
        metrics_json=res["metrics"],
        series_json=res["series"],
    )
    db.add(row)
    db.commit()
    return res


@router.get("/forecasts")
def list_forecasts(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ForecastResult).filter(ForecastResult.org_id == current_user.org_id).order_by(ForecastResult.created_at.desc()).limit(25).all()
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "metric_column": r.metric_column,
            "method": r.method,
            "horizon": r.horizon,
            "metrics": r.metrics_json,
            "series": r.series_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/models/train")
def train_model(
    payload: TrainModelRequest,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = _get_org_dataset(db, payload.dataset_id, current_user.org_id)
    records = load_dataset_records(db, ds)
    try:
        trained = train_predictive_model(records, payload.target_column)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    model = MLModel(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        name=payload.name,
        task_type="classification",
        algorithm=trained["algorithm"],
        target_column=payload.target_column,
    )
    db.add(model)
    db.flush()
    db.add(MLModelVersion(
        model_id=model.id,
        version=1,
        metrics_json=trained["metrics"],
        params_json={"features": trained["features"]},
        feature_importance_json=trained["feature_importance"],
    ))
    db.commit()
    return {"model_id": model.id, "name": model.name, **trained}


@router.get("/recommendations/{dataset_id}")
def get_recommendations(
    dataset_id: int,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    ds = _get_org_dataset(db, dataset_id, current_user.org_id)
    schema = db.query(DatasetSchema).filter(DatasetSchema.dataset_id == ds.id, DatasetSchema.version == ds.current_version).first()
    cols = schema.columns_json if schema else []
    return recommend_reports(ds.name, cols)

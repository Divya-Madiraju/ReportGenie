"""Interactive BI Dashboards, widget layout, and KPI overview API."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import (
    AnomalyRecord,
    BusinessInsight,
    Dashboard,
    DashboardWidget,
    DataSource,
    Dataset,
    GeneratedReport,
    ReportDefinition,
    ReportSchedule,
    User,
)
from app.services.bi_service import compute_widget_data
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/dashboards", tags=["BI & Dashboards"])


class DashboardCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category: str = "executive"
    description: str = ""
    is_shared: bool = True


class WidgetCreate(BaseModel):
    dataset_id: int
    title: str = Field(min_length=2, max_length=200)
    widget_type: str = "bar"
    config: Dict[str, Any] = {}
    position_x: int = 0
    position_y: int = 0
    width: int = 6
    height: int = 4


@router.get("/overview")
def platform_overview(
    current_user: User = Depends(require_permission("dashboards:read")),
    db: Session = Depends(get_db),
):
    oid = current_user.org_id
    datasets = db.query(Dataset).filter(Dataset.org_id == oid).all()
    avg_quality = round(sum(d.quality_score for d in datasets) / len(datasets), 1) if datasets else 100.0
    total_rows = sum(d.row_count for d in datasets)
    return {
        "data_sources": db.query(DataSource).filter(DataSource.org_id == oid).count(),
        "datasets": len(datasets),
        "total_records": total_rows,
        "avg_quality_score": avg_quality,
        "reports": db.query(ReportDefinition).filter(ReportDefinition.org_id == oid).count(),
        "generated_reports": db.query(GeneratedReport).filter(GeneratedReport.org_id == oid).count(),
        "active_schedules": db.query(ReportSchedule).filter(ReportSchedule.org_id == oid, ReportSchedule.is_active == True).count(),
        "open_anomalies": db.query(AnomalyRecord).filter(AnomalyRecord.org_id == oid, AnomalyRecord.is_acknowledged == False).count(),
        "unread_insights": db.query(BusinessInsight).filter(BusinessInsight.org_id == oid, BusinessInsight.is_read == False).count(),
    }


@router.get("")
def list_dashboards(
    current_user: User = Depends(require_permission("dashboards:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(Dashboard).filter(Dashboard.org_id == current_user.org_id).order_by(Dashboard.is_default.desc(), Dashboard.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "category": d.category,
            "description": d.description,
            "is_default": d.is_default,
            "is_shared": d.is_shared,
            "widget_count": len(d.widgets),
        }
        for d in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_dashboard(
    payload: DashboardCreate,
    current_user: User = Depends(require_permission("dashboards:write")),
    db: Session = Depends(get_db),
):
    d = Dashboard(org_id=current_user.org_id, owner_id=current_user.id, **payload.model_dump())
    db.add(d)
    db.commit()
    db.refresh(d)
    return {"id": d.id, "name": d.name, "category": d.category}


@router.get("/{dashboard_id}")
def get_dashboard_with_data(
    dashboard_id: int,
    filter_column: Optional[str] = None,
    filter_value: Optional[str] = None,
    current_user: User = Depends(require_permission("dashboards:read")),
    db: Session = Depends(get_db),
):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")

    cache: Dict[int, list] = {}
    widgets_out = []
    for w in dash.widgets:
        cfg = dict(w.config_json)
        if filter_column and filter_value:
            cfg["filter_column"] = filter_column
            cfg["filter_value"] = filter_value
        records = []
        if w.dataset_id:
            if w.dataset_id not in cache:
                ds = db.get(Dataset, w.dataset_id)
                cache[w.dataset_id] = load_dataset_records(db, ds) if ds and ds.org_id == current_user.org_id else []
            records = cache[w.dataset_id]
        rendered = compute_widget_data(records, w.widget_type, cfg)
        widgets_out.append({
            "id": w.id,
            "title": w.title,
            "widget_type": w.widget_type,
            "dataset_id": w.dataset_id,
            "position_x": w.position_x,
            "position_y": w.position_y,
            "width": w.width,
            "height": w.height,
            "config": w.config_json,
            "rendered": rendered,
        })
    return {
        "id": dash.id,
        "name": dash.name,
        "category": dash.category,
        "description": dash.description,
        "widgets": widgets_out,
    }


@router.post("/{dashboard_id}/widgets", status_code=status.HTTP_201_CREATED)
def add_widget(
    dashboard_id: int,
    payload: WidgetCreate,
    current_user: User = Depends(require_permission("dashboards:write")),
    db: Session = Depends(get_db),
):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    w = DashboardWidget(
        dashboard_id=dash.id,
        dataset_id=payload.dataset_id,
        title=payload.title,
        widget_type=payload.widget_type,
        config_json=payload.config,
        position_x=payload.position_x,
        position_y=payload.position_y,
        width=payload.width,
        height=payload.height,
    )
    db.add(w)
    db.commit()
    db.refresh(w)
    return {"id": w.id, "title": w.title, "widget_type": w.widget_type}


@router.delete("/{dashboard_id}/widgets/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_widget(
    dashboard_id: int,
    widget_id: int,
    current_user: User = Depends(require_permission("dashboards:write")),
    db: Session = Depends(get_db),
):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    w = db.query(DashboardWidget).filter(DashboardWidget.id == widget_id, DashboardWidget.dashboard_id == dash.id).first()
    if w:
        db.delete(w)
        db.commit()

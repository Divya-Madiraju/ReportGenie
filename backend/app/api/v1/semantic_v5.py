"""Semantic Data Layer API: versioned business metrics, semantic models, and governed evaluation."""

from __future__ import annotations

import re
from typing import Dict, List

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, SemanticMetric, SemanticModel, User
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/semantic", tags=["Semantic Data Layer"])

_AGG_RE = re.compile(r"^(SUM|AVG|MEAN|MIN|MAX|COUNT)\s*\(\s*([A-Za-z_][A-Za-z0-9_]*|\*)\s*\)$", re.IGNORECASE)


class MetricCreateIn(BaseModel):
    dataset_id: int
    name: str = Field(min_length=2, max_length=140)
    display_name: str = Field(min_length=2, max_length=180)
    description: str = ""
    expression: str  # e.g. SUM(revenue)
    dimension_col: str = ""
    unit: str = "number"
    allowed_roles: List[str] = []
    certified: bool = False


class SemanticModelIn(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    domain: str = "analytics"
    datasets: List[int] = []
    relationships: List[Dict] = []
    glossary_map: Dict[str, str] = {}


def _eval_metric(records: List[Dict], expression: str, dimension_col: str = "") -> Dict:
    m = _AGG_RE.match(expression.strip())
    if not m:
        raise ValueError("Metric expression must match AGG(column), e.g. SUM(revenue), AVG(profit), COUNT(*).")
    agg = m.group(1).upper()
    col = m.group(2)
    if not records:
        return {"value": 0, "breakdown": []}
    df = pd.DataFrame(records)
    if col != "*" and col not in df.columns:
        raise ValueError(f"Column '{col}' not found in dataset.")

    def _agg_series(frame: pd.DataFrame) -> float:
        if agg == "COUNT":
            return float(len(frame))
        s = pd.to_numeric(frame[col], errors="coerce").dropna()
        if s.empty:
            return 0.0
        if agg == "SUM":
            return float(s.sum())
        if agg in {"AVG", "MEAN"}:
            return float(s.mean())
        if agg == "MIN":
            return float(s.min())
        return float(s.max())

    total = round(_agg_series(df), 2)
    breakdown = []
    if dimension_col and dimension_col in df.columns:
        for key, grp in df.groupby(dimension_col):
            breakdown.append({"dimension": str(key), "value": round(_agg_series(grp), 2)})
        breakdown.sort(key=lambda x: x["value"], reverse=True)
    return {"value": total, "breakdown": breakdown[:20]}


@router.get("/metrics")
def list_metrics(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(SemanticMetric).filter(SemanticMetric.org_id == current_user.org_id).order_by(SemanticMetric.name, SemanticMetric.version.desc()).all()
    visible = [
        {
            "id": m.id, "dataset_id": m.dataset_id, "name": m.name, "display_name": m.display_name,
            "description": m.description, "expression": m.expression, "dimension_col": m.dimension_col,
            "unit": m.unit, "version": m.version, "certified": m.certified, "allowed_roles": m.allowed_roles_json,
        }
        for m in rows
        if not m.allowed_roles_json or current_user.role in m.allowed_roles_json or current_user.role in {"super_admin", "org_admin"}
    ]
    return visible


@router.post("/metrics", status_code=status.HTTP_201_CREATED)
def create_metric(payload: MetricCreateIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    if not _AGG_RE.match(payload.expression.strip()):
        raise HTTPException(status_code=400, detail="Expression must match AGG(column), e.g. SUM(revenue).")
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    latest = db.query(SemanticMetric).filter(SemanticMetric.org_id == current_user.org_id, SemanticMetric.name == payload.name).order_by(SemanticMetric.version.desc()).first()
    next_ver = (latest.version + 1) if latest else 1
    row = SemanticMetric(
        org_id=current_user.org_id, dataset_id=ds.id, name=payload.name, display_name=payload.display_name,
        description=payload.description, expression=payload.expression.strip(), dimension_col=payload.dimension_col,
        unit=payload.unit, version=next_ver, allowed_roles_json=payload.allowed_roles, certified=payload.certified,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name, "version": row.version}


@router.post("/metrics/{metric_id}/query")
def query_metric(metric_id: int, current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    m = db.query(SemanticMetric).filter(SemanticMetric.id == metric_id, SemanticMetric.org_id == current_user.org_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Semantic metric not found.")
    if m.allowed_roles_json and current_user.role not in m.allowed_roles_json and current_user.role not in {"super_admin", "org_admin"}:
        raise HTTPException(status_code=403, detail="Role not authorized for this metric.")
    ds = db.get(Dataset, m.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Linked dataset not found.")
    try:
        res = _eval_metric(load_dataset_records(db, ds), m.expression, m.dimension_col)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"metric": m.name, "version": m.version, "expression": m.expression, "unit": m.unit, **res}


@router.get("/models")
def list_models(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(SemanticModel).filter(SemanticModel.org_id == current_user.org_id).all()
    return [{"id": x.id, "name": x.name, "domain": x.domain, "datasets": x.datasets_json, "relationships": x.relationships_json, "glossary_map": x.glossary_map_json} for x in rows]


@router.post("/models", status_code=status.HTTP_201_CREATED)
def create_model(payload: SemanticModelIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    row = SemanticModel(org_id=current_user.org_id, name=payload.name, domain=payload.domain, datasets_json=payload.datasets, relationships_json=payload.relationships, glossary_map_json=payload.glossary_map)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name}

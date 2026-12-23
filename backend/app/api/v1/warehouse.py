"""Enterprise Data Warehouse API: star/snowflake schemas, SCD2 dimensions, facts, data marts, load logs."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import (
    DataMart,
    Dataset,
    DimensionTable,
    FactTable,
    SCDHistoryRecord,
    User,
    WarehouseLoadLog,
    WarehouseSchema,
)
from app.services.ingestion_engine import load_dataset_records
from app.services.warehouse_engine import load_dimension_scd, load_fact_table, materialize_data_mart

router = APIRouter(prefix="/warehouse", tags=["Data Warehouse"])


class WarehouseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    schema_type: str = "star"
    description: str = ""
    refresh_cron: str = "0 2 * * *"


class DimensionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    source_dataset_id: Optional[int] = None
    natural_key: str
    attributes: List[str] = []
    scd_type: int = 2
    parent_dimension_id: Optional[int] = None


class FactCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    source_dataset_id: Optional[int] = None
    grain_description: str = ""
    measures: List[str] = []
    dimension_keys: List[str] = []


class DataMartCreate(BaseModel):
    warehouse_id: int
    name: str = Field(min_length=2, max_length=200)
    domain: str = "finance"
    query_spec: Dict[str, Any] = {}


@router.get("/schemas")
def list_warehouses(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(WarehouseSchema).filter(WarehouseSchema.org_id == current_user.org_id).order_by(WarehouseSchema.created_at.desc()).all()
    return [
        {
            "id": w.id,
            "name": w.name,
            "schema_type": w.schema_type,
            "description": w.description,
            "refresh_cron": w.refresh_cron,
            "last_refreshed_at": w.last_refreshed_at,
            "dimensions": [
                {"id": d.id, "name": d.name, "natural_key": d.natural_key, "scd_type": d.scd_type, "row_count": d.row_count, "attributes": d.attributes_json, "source_dataset_id": d.source_dataset_id, "parent_dimension_id": d.parent_dimension_id}
                for d in w.dimensions
            ],
            "facts": [
                {"id": f.id, "name": f.name, "grain_description": f.grain_description, "measures": f.measures_json, "dimension_keys": f.dimension_keys_json, "index_hints": f.index_hints_json, "row_count": f.row_count, "source_dataset_id": f.source_dataset_id}
                for f in w.facts
            ],
        }
        for w in rows
    ]


@router.post("/schemas", status_code=status.HTTP_201_CREATED)
def create_warehouse(payload: WarehouseCreate, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    if payload.schema_type not in {"star", "snowflake"}:
        raise HTTPException(status_code=400, detail="schema_type must be 'star' or 'snowflake'.")
    w = WarehouseSchema(org_id=current_user.org_id, **payload.model_dump())
    db.add(w)
    db.commit()
    db.refresh(w)
    return {"id": w.id, "name": w.name, "schema_type": w.schema_type}


@router.post("/schemas/{wh_id}/dimensions", status_code=status.HTTP_201_CREATED)
def create_dimension(wh_id: int, payload: DimensionCreate, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    wh = db.query(WarehouseSchema).filter(WarehouseSchema.id == wh_id, WarehouseSchema.org_id == current_user.org_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse schema not found.")
    dim = DimensionTable(
        warehouse_id=wh.id,
        org_id=current_user.org_id,
        source_dataset_id=payload.source_dataset_id,
        name=payload.name,
        natural_key=payload.natural_key,
        attributes_json=payload.attributes,
        scd_type=1 if payload.scd_type == 1 else 2,
        parent_dimension_id=payload.parent_dimension_id,
    )
    db.add(dim)
    db.commit()
    db.refresh(dim)
    return {"id": dim.id, "name": dim.name, "scd_type": dim.scd_type}


@router.post("/dimensions/{dim_id}/load")
def trigger_dimension_load(dim_id: int, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    dim = db.query(DimensionTable).filter(DimensionTable.id == dim_id, DimensionTable.org_id == current_user.org_id).first()
    if not dim or not dim.source_dataset_id:
        raise HTTPException(status_code=404, detail="Dimension or source dataset not found.")
    ds = db.query(Dataset).filter(Dataset.id == dim.source_dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Source dataset missing.")
    return load_dimension_scd(db, dim, load_dataset_records(db, ds))


@router.get("/dimensions/{dim_id}/history")
def get_dimension_history(dim_id: int, current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = (
        db.query(SCDHistoryRecord)
        .filter(SCDHistoryRecord.dimension_id == dim_id, SCDHistoryRecord.org_id == current_user.org_id)
        .order_by(SCDHistoryRecord.natural_key_value, SCDHistoryRecord.version.desc())
        .limit(200)
        .all()
    )
    return [
        {"key": r.natural_key_value, "version": r.version, "is_current": r.is_current, "attributes": r.attributes_json, "valid_from": r.valid_from, "valid_to": r.valid_to}
        for r in rows
    ]


@router.post("/schemas/{wh_id}/facts", status_code=status.HTTP_201_CREATED)
def create_fact(wh_id: int, payload: FactCreate, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    wh = db.query(WarehouseSchema).filter(WarehouseSchema.id == wh_id, WarehouseSchema.org_id == current_user.org_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse schema not found.")
    fact = FactTable(
        warehouse_id=wh.id,
        org_id=current_user.org_id,
        source_dataset_id=payload.source_dataset_id,
        name=payload.name,
        grain_description=payload.grain_description,
        measures_json=payload.measures,
        dimension_keys_json=payload.dimension_keys,
    )
    db.add(fact)
    db.commit()
    db.refresh(fact)
    return {"id": fact.id, "name": fact.name}


@router.post("/facts/{fact_id}/load")
def trigger_fact_load(fact_id: int, mode: str = "incremental", current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    fact = db.query(FactTable).filter(FactTable.id == fact_id, FactTable.org_id == current_user.org_id).first()
    if not fact or not fact.source_dataset_id:
        raise HTTPException(status_code=404, detail="Fact table or source dataset not found.")
    ds = db.query(Dataset).filter(Dataset.id == fact.source_dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Source dataset missing.")
    return load_fact_table(db, fact, load_dataset_records(db, ds), mode=mode)


@router.get("/marts")
def list_marts(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(DataMart).filter(DataMart.org_id == current_user.org_id).order_by(DataMart.created_at.desc()).all()
    return [
        {"id": m.id, "warehouse_id": m.warehouse_id, "name": m.name, "domain": m.domain, "row_count": m.row_count, "last_materialized_at": m.last_materialized_at, "preview": m.materialized_rows_json[:20]}
        for m in rows
    ]


@router.post("/marts", status_code=status.HTTP_201_CREATED)
def create_mart(payload: DataMartCreate, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    mart = DataMart(org_id=current_user.org_id, warehouse_id=payload.warehouse_id, name=payload.name, domain=payload.domain, query_spec_json=payload.query_spec)
    db.add(mart)
    db.commit()
    db.refresh(mart)
    return {"id": mart.id, "name": mart.name}


@router.post("/marts/{mart_id}/materialize")
def run_mart_materialization(mart_id: int, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    mart = db.query(DataMart).filter(DataMart.id == mart_id, DataMart.org_id == current_user.org_id).first()
    if not mart:
        raise HTTPException(status_code=404, detail="Data mart not found.")
    try:
        return materialize_data_mart(db, mart)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/load-logs")
def list_load_logs(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(WarehouseLoadLog).filter(WarehouseLoadLog.org_id == current_user.org_id).order_by(WarehouseLoadLog.created_at.desc()).limit(100).all()
    return [
        {"id": l.id, "warehouse_id": l.warehouse_id, "target_name": l.target_name, "load_mode": l.load_mode, "rows_inserted": l.rows_inserted, "rows_updated": l.rows_updated, "duration_ms": l.duration_ms, "status": l.status, "created_at": l.created_at}
        for l in rows
    ]

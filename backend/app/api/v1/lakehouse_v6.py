"""Enterprise Data Lakehouse API (v6.0): Bronze, Silver, and Gold medallion architecture."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, DatasetSchema, LakehouseLayerTable, LineageEdge, User

router = APIRouter(prefix="/lakehouse", tags=["Enterprise Data Lakehouse"])


class RegisterBronzeIn(BaseModel):
    dataset_id: int
    name: str = Field(min_length=2, max_length=200)
    partition_key: str = ""
    storage_uri: str = "local://lakehouse/bronze"


class PromoteIn(BaseModel):
    target_layer: str = "silver"  # silver | gold
    partition_key: str = ""


@router.get("/tables")
def list_tables(layer: str | None = None, current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    q = db.query(LakehouseLayerTable).filter(LakehouseLayerTable.org_id == current_user.org_id)
    if layer:
        q = q.filter(LakehouseLayerTable.layer == layer)
    rows = q.order_by(LakehouseLayerTable.layer, LakehouseLayerTable.created_at.desc()).all()
    return [
        {
            "id": t.id, "dataset_id": t.dataset_id, "name": t.name, "layer": t.layer,
            "partition_key": t.partition_key, "schema_version": t.schema_version,
            "row_count": t.row_count, "quality_score": t.quality_score,
            "storage_uri": t.storage_uri, "promoted_from_id": t.promoted_from_id,
        }
        for t in rows
    ]


@router.get("/summary")
def lakehouse_summary(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(LakehouseLayerTable).filter(LakehouseLayerTable.org_id == current_user.org_id).all()
    counts = {"bronze": 0, "silver": 0, "gold": 0}
    total_rows = 0
    for r in rows:
        counts[r.layer] = counts.get(r.layer, 0) + 1
        total_rows += r.row_count
    avg_q = round(sum(r.quality_score for r in rows) / len(rows), 1) if rows else 100.0
    return {"layers": counts, "total_tables": len(rows), "total_rows": total_rows, "avg_quality_score": avg_q}


@router.post("/bronze", status_code=status.HTTP_201_CREATED)
def register_bronze(payload: RegisterBronzeIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    schema = db.query(DatasetSchema).filter(DatasetSchema.dataset_id == ds.id, DatasetSchema.version == ds.current_version).first()
    tbl = LakehouseLayerTable(
        org_id=current_user.org_id, dataset_id=ds.id, name=payload.name, layer="bronze",
        partition_key=payload.partition_key, schema_version=ds.current_version,
        schema_json=schema.columns_json if schema else [], row_count=ds.row_count,
        quality_score=ds.quality_score, storage_uri=payload.storage_uri,
    )
    db.add(tbl)
    db.commit()
    db.refresh(tbl)
    return {"id": tbl.id, "layer": tbl.layer, "name": tbl.name}


@router.post("/tables/{table_id}/promote", status_code=status.HTTP_201_CREATED)
def promote_table(table_id: int, payload: PromoteIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    src = db.query(LakehouseLayerTable).filter(LakehouseLayerTable.id == table_id, LakehouseLayerTable.org_id == current_user.org_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source lakehouse table not found.")
    target = payload.target_layer.lower()
    if target not in {"silver", "gold"}:
        raise HTTPException(status_code=400, detail="target_layer must be 'silver' or 'gold'.")
    promoted = LakehouseLayerTable(
        org_id=current_user.org_id, dataset_id=src.dataset_id,
        name=f"{src.name}_{target}", layer=target,
        partition_key=payload.partition_key or src.partition_key,
        schema_version=src.schema_version + 1, schema_json=src.schema_json,
        row_count=src.row_count, quality_score=min(100.0, src.quality_score + (2.0 if target == "silver" else 3.0)),
        storage_uri=f"local://lakehouse/{target}/{src.name}", promoted_from_id=src.id,
    )
    db.add(promoted)
    db.add(LineageEdge(
        org_id=current_user.org_id, upstream_type="lakehouse", upstream_id=src.name,
        downstream_type="lakehouse", downstream_id=promoted.name, transformation=f"promote_{src.layer}_to_{target}",
    ))
    db.commit()
    db.refresh(promoted)
    return {"id": promoted.id, "name": promoted.name, "layer": promoted.layer, "promoted_from_id": src.id}

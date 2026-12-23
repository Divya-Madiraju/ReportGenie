"""Enterprise Data Warehouse engine: star/snowflake schema design, SCD Type 1/2 tracking,
incremental loading, data mart materialization, and query optimization hints.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List

import pandas as pd
from sqlalchemy.orm import Session

from app.models import (
    DataMart,
    Dataset,
    DimensionTable,
    FactTable,
    SCDHistoryRecord,
    WarehouseLoadLog,
    WarehouseSchema,
)
from app.services.ingestion_engine import load_dataset_records


def load_dimension_scd(
    db: Session,
    dim: DimensionTable,
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Load dimension records with SCD Type 1 (overwrite) or Type 2 (historical versioning)."""
    t0 = time.perf_counter()
    now = datetime.now(timezone.utc)
    inserted = 0
    updated = 0
    attrs = dim.attributes_json or []

    for row in records:
        if dim.natural_key not in row:
            continue
        nk_val = str(row[dim.natural_key])
        payload = {a: row.get(a) for a in attrs} if attrs else {k: v for k, v in row.items() if k != dim.natural_key}
        current = (
            db.query(SCDHistoryRecord)
            .filter(
                SCDHistoryRecord.dimension_id == dim.id,
                SCDHistoryRecord.natural_key_value == nk_val,
                SCDHistoryRecord.is_current == True,
            )
            .first()
        )
        if not current:
            db.add(SCDHistoryRecord(
                org_id=dim.org_id,
                dimension_id=dim.id,
                natural_key_value=nk_val,
                version=1,
                attributes_json=payload,
                valid_from=now,
                is_current=True,
            ))
            inserted += 1
            db.flush()
            continue
        elif current.attributes_json != payload:
            if dim.scd_type == 1:
                current.attributes_json = payload
                current.valid_from = now
            else:
                current.is_current = False
                current.valid_to = now
                db.add(SCDHistoryRecord(
                    org_id=dim.org_id,
                    dimension_id=dim.id,
                    natural_key_value=nk_val,
                    version=current.version + 1,
                    attributes_json=payload,
                    valid_from=now,
                    is_current=True,
                ))
            updated += 1
        db.flush()

    dim.row_count = (
        db.query(SCDHistoryRecord)
        .filter(SCDHistoryRecord.dimension_id == dim.id, SCDHistoryRecord.is_current == True)
        .count()
    )
    dur_ms = int((time.perf_counter() - t0) * 1000)
    db.add(WarehouseLoadLog(
        org_id=dim.org_id,
        warehouse_id=dim.warehouse_id,
        target_name=f"dim:{dim.name}",
        load_mode=f"scd_type_{dim.scd_type}",
        rows_inserted=inserted,
        rows_updated=updated,
        duration_ms=dur_ms,
        status="completed",
    ))
    wh = db.get(WarehouseSchema, dim.warehouse_id)
    if wh:
        wh.last_refreshed_at = now
    db.commit()
    return {"dimension": dim.name, "scd_type": dim.scd_type, "inserted": inserted, "updated": updated, "current_rows": dim.row_count, "duration_ms": dur_ms}


def load_fact_table(db: Session, fact: FactTable, records: List[Dict[str, Any]], mode: str = "incremental") -> Dict[str, Any]:
    t0 = time.perf_counter()
    now = datetime.now(timezone.utc)
    if mode == "full":
        fact.row_count = len(records)
        inserted = len(records)
    else:
        fact.row_count += len(records)
        inserted = len(records)

    # Generate query optimization index hints based on dimension keys & measures
    hints = []
    for dk in (fact.dimension_keys_json or []):
        hints.append(f"CREATE INDEX IF NOT EXISTS ix_{fact.name}_{dk} ON {fact.name} ({dk});")
    if fact.dimension_keys_json:
        hints.append(f"PARTITION BY HASH ({fact.dimension_keys_json[0]});")
    fact.index_hints_json = hints

    dur_ms = int((time.perf_counter() - t0) * 1000)
    db.add(WarehouseLoadLog(
        org_id=fact.org_id,
        warehouse_id=fact.warehouse_id,
        target_name=f"fact:{fact.name}",
        load_mode=mode,
        rows_inserted=inserted,
        rows_updated=0,
        duration_ms=dur_ms,
        status="completed",
    ))
    wh = db.get(WarehouseSchema, fact.warehouse_id)
    if wh:
        wh.last_refreshed_at = now
    db.commit()
    return {"fact": fact.name, "mode": mode, "inserted": inserted, "total_rows": fact.row_count, "index_hints": hints, "duration_ms": dur_ms}


def materialize_data_mart(db: Session, mart: DataMart) -> Dict[str, Any]:
    spec = mart.query_spec_json or {}
    ds_id = spec.get("dataset_id")
    if not ds_id:
        raise ValueError("Data mart query_spec requires 'dataset_id'.")
    ds = db.query(Dataset).filter(Dataset.id == int(ds_id), Dataset.org_id == mart.org_id).first()
    if not ds:
        raise ValueError("Source dataset for data mart not found.")
    records = load_dataset_records(db, ds)
    if not records:
        mart.materialized_rows_json = []
        mart.row_count = 0
        db.commit()
        return {"mart": mart.name, "row_count": 0, "rows": []}

    df = pd.DataFrame(records)
    group_by = [g for g in spec.get("group_by", []) if g in df.columns]
    metrics = {k: v for k, v in (spec.get("metrics") or {}).items() if k in df.columns and v in {"sum", "mean", "min", "max", "count"}}
    if group_by and metrics:
        work = df.copy()
        for col in metrics:
            if metrics[col] != "count":
                work[col] = pd.to_numeric(work[col], errors="coerce").fillna(0.0)
        df = work.groupby(group_by, as_index=False).agg(metrics)
    rows = df.head(500).to_dict(orient="records")
    mart.materialized_rows_json = rows
    mart.row_count = len(rows)
    mart.last_materialized_at = datetime.now(timezone.utc)
    db.commit()
    return {"mart": mart.name, "row_count": len(rows), "rows": rows[:50]}

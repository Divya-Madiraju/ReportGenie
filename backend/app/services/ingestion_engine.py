"""Automated multi-source data ingestion engine with deduplication, validation, retries, and quarantine."""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.connectors.registry import registry
from app.core.security import decrypt_json
from app.models import (
    Dataset,
    DatasetRecord,
    DatasetSchema,
    DatasetVersion,
    DataSource,
    FailedIngestionRecord,
    IngestionExecutionLog,
    IngestionJob,
)


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "dataset"


def compute_row_hash(row: Dict[str, Any]) -> str:
    canonical = json.dumps(row, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def ensure_dataset(
    db: Session,
    org_id: int,
    name: str,
    data_source_id: Optional[int] = None,
    category: str = "general",
    user_id: Optional[int] = None,
) -> Dataset:
    base_slug = _slugify(name)
    existing = db.query(Dataset).filter(Dataset.org_id == org_id, Dataset.slug == base_slug).first()
    if existing:
        return existing
    ds = Dataset(
        org_id=org_id,
        data_source_id=data_source_id,
        name=name,
        slug=base_slug,
        category=category,
        created_by=user_id,
    )
    db.add(ds)
    db.flush()
    return ds


def load_dataset_records(db: Session, dataset: Dataset, limit: Optional[int] = None) -> List[Dict[str, Any]]:
    q = (
        db.query(DatasetRecord)
        .filter(DatasetRecord.dataset_id == dataset.id, DatasetRecord.version == dataset.current_version)
        .order_by(DatasetRecord.id.asc())
    )
    if limit:
        q = q.limit(limit)
    return [r.data_json for r in q.all()]


def save_dataset_version(
    db: Session,
    dataset: Dataset,
    records: List[Dict[str, Any]],
    schema_cols: List[Dict[str, str]],
    change_summary: str,
    user_id: Optional[int] = None,
) -> DatasetVersion:
    new_ver = dataset.current_version + 1 if dataset.row_count > 0 else 1
    checksum_src = json.dumps(records[:500], sort_keys=True, default=str)
    checksum = hashlib.sha256(checksum_src.encode("utf-8")).hexdigest()

    for row in records:
        clean_row = {str(k): _json_safe(v) for k, v in row.items()}
        db.add(
            DatasetRecord(
                dataset_id=dataset.id,
                org_id=dataset.org_id,
                version=new_ver,
                row_hash=compute_row_hash(clean_row),
                data_json=clean_row,
            )
        )

    db.add(DatasetSchema(dataset_id=dataset.id, version=new_ver, columns_json=schema_cols))
    ver = DatasetVersion(
        dataset_id=dataset.id,
        version=new_ver,
        row_count=len(records),
        checksum=checksum,
        change_summary=change_summary,
        created_by=user_id,
    )
    db.add(ver)

    dataset.current_version = new_ver
    dataset.row_count = len(records)
    dataset.column_count = len(schema_cols)
    dataset.last_refreshed_at = datetime.now(timezone.utc)
    db.flush()
    return ver


def _json_safe(val: Any) -> Any:
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, (list, dict)):
        return val
    return str(val)


def run_ingestion_job(db: Session, job: IngestionJob, user_id: Optional[int] = None) -> IngestionExecutionLog:
    source = db.get(DataSource, job.data_source_id)
    if not source:
        raise ValueError(f"Data source {job.data_source_id} not found.")

    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    log = IngestionExecutionLog(
        org_id=job.org_id,
        job_id=job.id,
        status="running",
        started_at=started,
    )
    db.add(log)
    db.flush()

    cfg = source.connector_config.config_json if source.connector_config else {}
    creds = decrypt_json(source.credential.encrypted_payload) if source.credential and source.credential.encrypted_payload else {}
    connector = registry.create(source.source_type, cfg, creds)

    records: List[Dict[str, Any]] = []
    attempts = 0
    last_err = ""
    while attempts < max(1, job.max_retries):
        attempts += 1
        try:
            records = connector.fetch_records()
            last_err = ""
            break
        except Exception as exc:
            last_err = str(exc)

    log.attempts = attempts
    if last_err:
        log.status = "failed"
        log.error_message = last_err
        log.finished_at = datetime.now(timezone.utc)
        log.duration_ms = int((time.perf_counter() - t0) * 1000)
        job.last_status = "failed"
        job.last_run_at = log.finished_at
        source.failure_count += 1
        source.last_error = last_err
        db.commit()
        db.refresh(log)
        return log

    log.rows_read = len(records)
    dataset = db.get(Dataset, job.target_dataset_id) if job.target_dataset_id else None
    if not dataset:
        dataset = ensure_dataset(db, job.org_id, f"{source.name} Dataset", source.id, "ingested", user_id)
        job.target_dataset_id = dataset.id

    existing_hashes = set()
    if job.mode == "incremental" and job.deduplicate:
        existing_rows = db.query(DatasetRecord.row_hash).filter(
            DatasetRecord.dataset_id == dataset.id, DatasetRecord.version == dataset.current_version
        ).all()
        existing_hashes = {h[0] for h in existing_rows}

    accepted: List[Dict[str, Any]] = []
    seen_hashes = set(existing_hashes)
    dups = 0
    rejected = 0

    for row in records:
        if not isinstance(row, dict) or not any(v not in (None, "") for v in row.values()):
            rejected += 1
            db.add(FailedIngestionRecord(org_id=job.org_id, execution_log_id=log.id, raw_record_json=row if isinstance(row, dict) else {"raw": str(row)}, reason="Empty or malformed record"))
            continue
        rh = compute_row_hash(row)
        if job.deduplicate and rh in seen_hashes:
            dups += 1
            continue
        seen_hashes.add(rh)
        accepted.append(row)

    if job.mode == "incremental" and dataset.row_count > 0:
        final_rows = load_dataset_records(db, dataset) + accepted
    else:
        final_rows = accepted

    schema_cols = connector.infer_schema(final_rows)
    save_dataset_version(
        db,
        dataset,
        final_rows,
        schema_cols,
        change_summary=f"Ingestion job '{job.name}' ({job.mode}): +{len(accepted)} loaded, {dups} deduped, {rejected} rejected",
        user_id=user_id,
    )

    source.status = "connected"
    source.last_success_at = datetime.now(timezone.utc)
    source.last_error = ""
    log.rows_loaded = len(accepted)
    log.rows_rejected = rejected
    log.duplicates_skipped = dups
    log.status = "completed"
    log.finished_at = datetime.now(timezone.utc)
    log.duration_ms = int((time.perf_counter() - t0) * 1000)
    job.last_status = "completed"
    job.last_run_at = log.finished_at
    db.commit()
    db.refresh(log)
    return log

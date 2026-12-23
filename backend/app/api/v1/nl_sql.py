"""Natural Language to SQL API: schema-aware generation, read-only execution, validation, and history."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.exceptions import SafeQueryViolationError
from app.db.session import get_db
from app.models import DataAccessEvent, Dataset, DatasetSchema, NLSQLQueryHistory, User
from app.services.ingestion_engine import load_dataset_records
from app.services.nl_sql_engine import execute_readonly_on_records, generate_sql_from_nl, sanitize_identifier

router = APIRouter(prefix="/nl-sql", tags=["Natural Language to SQL"])


class NLSQLRequest(BaseModel):
    dataset_id: int
    question: str = Field(min_length=3, max_length=600)
    custom_sql: str = ""
    max_rows: int = Field(default=100, ge=1, le=500)


@router.post("/query")
def run_nl_sql(
    payload: NLSQLRequest,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    schema_row = (
        db.query(DatasetSchema)
        .filter(DatasetSchema.dataset_id == ds.id, DatasetSchema.version == ds.current_version)
        .first()
    )
    cols = schema_row.columns_json if schema_row else []
    tbl_name = sanitize_identifier(ds.slug or ds.name)

    if payload.custom_sql.strip():
        sql = payload.custom_sql.strip()
        explanation = "User-supplied read-only SQL validated against tenant schema allowlist."
    else:
        gen = generate_sql_from_nl(payload.question, tbl_name, cols, max_rows=payload.max_rows)
        sql = gen["sql"]
        explanation = gen["explanation"]

    records = load_dataset_records(db, ds)
    try:
        res = execute_readonly_on_records(tbl_name, records, sql, max_rows=payload.max_rows)
    except SafeQueryViolationError as exc:
        db.add(NLSQLQueryHistory(
            org_id=current_user.org_id, user_id=current_user.id, dataset_id=ds.id,
            question=payload.question, generated_sql=sql, explanation=explanation,
            status="blocked", error_message=exc.message,
        ))
        db.commit()
        raise HTTPException(status_code=403, detail={"code": exc.error_code, "message": exc.message}) from exc
    except Exception as exc:
        db.add(NLSQLQueryHistory(
            org_id=current_user.org_id, user_id=current_user.id, dataset_id=ds.id,
            question=payload.question, generated_sql=sql, explanation=explanation,
            status="error", error_message=str(exc),
        ))
        db.commit()
        raise HTTPException(status_code=400, detail=f"SQL execution error: {exc}") from exc

    hist = NLSQLQueryHistory(
        org_id=current_user.org_id, user_id=current_user.id, dataset_id=ds.id,
        question=payload.question, generated_sql=res["sql"], explanation=explanation,
        status="executed", row_count=res["row_count"], duration_ms=res["duration_ms"],
    )
    db.add(hist)
    db.add(DataAccessEvent(
        org_id=current_user.org_id, user_id=current_user.id, user_email=current_user.email,
        resource_type="nl_sql", resource_id=str(ds.id), operation="select", row_count=res["row_count"],
    ))
    db.commit()
    return {
        "history_id": hist.id,
        "table_name": tbl_name,
        "explanation": explanation,
        **res,
    }


@router.get("/history")
def list_history(
    limit: int = 50,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(NLSQLQueryHistory)
        .filter(NLSQLQueryHistory.org_id == current_user.org_id)
        .order_by(NLSQLQueryHistory.created_at.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "question": r.question,
            "generated_sql": r.generated_sql,
            "explanation": r.explanation,
            "status": r.status,
            "row_count": r.row_count,
            "duration_ms": r.duration_ms,
            "error_message": r.error_message,
            "created_at": r.created_at,
        }
        for r in rows
    ]

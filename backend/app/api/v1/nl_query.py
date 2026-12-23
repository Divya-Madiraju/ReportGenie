"""Natural Language Report Query API endpoint with safety guardrails."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.core.exceptions import SafeQueryViolationError
from app.db.session import get_db
from app.models import Dataset, User
from app.services.ingestion_engine import load_dataset_records
from app.services.nl_query_engine import compile_and_execute_nl_query

router = APIRouter(prefix="/nl-query", tags=["Natural Language Reporting"])


class NLQueryRequest(BaseModel):
    dataset_id: int
    query: str = Field(min_length=3, max_length=500)


@router.post("")
def execute_nl_query(
    payload: NLQueryRequest,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    cols = list(records[0].keys()) if records else []
    try:
        res = compile_and_execute_nl_query(payload.query, ds.name, records, cols)
    except SafeQueryViolationError as exc:
        record_audit(db, current_user, "nl_query.blocked", "dataset", ds.id, {"query": payload.query})
        raise HTTPException(status_code=403, detail={"code": exc.error_code, "message": exc.message}) from exc
    record_audit(db, current_user, "nl_query.execute", "dataset", ds.id, {"intent": res["intent"]})
    return res

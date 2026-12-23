"""Document & Report Intelligence API (v6.0): extraction, classification, summaries & metadata search."""

from __future__ import annotations

import csv
import io
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import IngestedDocument, User

router = APIRouter(prefix="/documents", tags=["Document Intelligence"])


class DocumentIn(BaseModel):
    title: str = Field(min_length=2, max_length=220)
    filename: str = ""
    raw_text: str = Field(min_length=10)
    mapped_dataset_id: Optional[int] = None
    tags: List[str] = []


def _classify_doc(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ["revenue", "balance sheet", "ebitda", "invoice", "profit"]):
        return "financial"
    if any(k in low for k in ["agreement", "clause", "liability", "whereas", "contract"]):
        return "contract"
    if any(k in low for k in ["memo", "agenda", "minutes", "action items"]):
        return "memo"
    return "report"


def _summarize_doc(text: str) -> str:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    return " ".join(sents[:3])[:500]


def _extract_csv_tables(text: str) -> list:
    lines = [ln for ln in text.splitlines() if "," in ln]
    if len(lines) >= 2:
        try:
            reader = list(csv.DictReader(io.StringIO("\n".join(lines[:20]))))
            if reader:
                return [{"columns": list(reader[0].keys()), "rows": reader[:10]}]
        except Exception:
            pass
    return []


@router.get("")
def list_documents(q: str = "", current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = db.query(IngestedDocument).filter(IngestedDocument.org_id == current_user.org_id).order_by(IngestedDocument.created_at.desc()).all()
    low = q.lower().strip()
    return [
        {"id": d.id, "title": d.title, "doc_type": d.doc_type, "filename": d.filename, "summary": d.summary, "tables_found": len(d.extracted_tables_json or []), "mapped_dataset_id": d.mapped_dataset_id, "tags": d.tags_json, "created_at": d.created_at}
        for d in rows
        if not low or low in d.title.lower() or low in d.extracted_text.lower() or low in d.doc_type.lower()
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def ingest_document(payload: DocumentIn, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    dtype = _classify_doc(payload.raw_text)
    summ = _summarize_doc(payload.raw_text)
    tables = _extract_csv_tables(payload.raw_text)
    doc = IngestedDocument(
        org_id=current_user.org_id, title=payload.title, doc_type=dtype,
        filename=payload.filename, summary=summ, extracted_text=payload.raw_text,
        extracted_tables_json=tables, mapped_dataset_id=payload.mapped_dataset_id, tags_json=payload.tags,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {"id": doc.id, "title": doc.title, "doc_type": doc.doc_type, "summary": doc.summary, "tables_found": len(tables)}

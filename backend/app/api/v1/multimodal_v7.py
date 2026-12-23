"""Multimodal Document Intelligence API (v7.0).

Extends v6.0 documents with structured key-value & entity extraction, document
comparison, graceful OCR capability status, and document-to-report conversion.
"""

from __future__ import annotations

import difflib
import importlib.util
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, IngestedDocument, ReportDefinition, User

router = APIRouter(prefix="/multimodal", tags=["Multimodal Document Intelligence"])


class CompareDocsIn(BaseModel):
    doc_a_id: int
    doc_b_id: int


class ExtractIn(BaseModel):
    text: str = Field(min_length=5, max_length=20000)


class ToReportIn(BaseModel):
    doc_id: int
    report_title: Optional[str] = None


def _extract_structured(text: str) -> dict:
    kv = {}
    for line in text.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if 1 < len(k) <= 40 and v:
                kv[k] = v[:160]
    currencies = re.findall(r"(?:\$|USD\s*|EUR\s*|INR\s*)\d[\d,]*(?:\.\d+)?", text)
    percentages = re.findall(r"\b\d+(?:\.\d+)?%", text)
    dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", text)
    emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    return {
        "key_values": kv,
        "monetary_amounts": currencies[:15],
        "percentages": percentages[:15],
        "dates": dates[:15],
        "emails": emails[:10],
        "word_count": len(text.split()),
    }


@router.get("/capabilities")
def multimodal_capabilities(current_user: User = Depends(require_permission("reports:read"))):
    return {
        "text_extraction": True,
        "csv_table_extraction": True,
        "structured_kv_extraction": True,
        "document_comparison": True,
        "ocr_tesseract_installed": importlib.util.find_spec("pytesseract") is not None,
        "pdf_parser_installed": importlib.util.find_spec("pypdf") is not None,
        "note": "Core extraction and comparison run locally with zero external API keys. OCR requires optional pytesseract.",
    }


@router.post("/extract")
def extract_structured_entities(
    payload: ExtractIn,
    current_user: User = Depends(require_permission("reports:read")),
):
    return _extract_structured(payload.text)


@router.post("/compare")
def compare_documents(
    payload: CompareDocsIn,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    a = db.query(IngestedDocument).filter(IngestedDocument.id == payload.doc_a_id, IngestedDocument.org_id == current_user.org_id).first()
    b = db.query(IngestedDocument).filter(IngestedDocument.id == payload.doc_b_id, IngestedDocument.org_id == current_user.org_id).first()
    if not a or not b:
        raise HTTPException(status_code=404, detail="One or both documents not found.")
    ratio = difflib.SequenceMatcher(None, a.extracted_text, b.extracted_text).ratio()
    diff_lines = list(difflib.unified_diff(
        a.extracted_text.splitlines(), b.extracted_text.splitlines(),
        fromfile=a.title, tofile=b.title, lineterm="", n=1,
    ))
    return {
        "doc_a": {"id": a.id, "title": a.title, "type": a.doc_type},
        "doc_b": {"id": b.id, "title": b.title, "type": b.doc_type},
        "similarity_pct": round(ratio * 100.0, 2),
        "diff_preview": diff_lines[:60],
    }


@router.post("/to-report", status_code=status.HTTP_201_CREATED)
def document_to_report(
    payload: ToReportIn,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    doc = db.query(IngestedDocument).filter(IngestedDocument.id == payload.doc_id, IngestedDocument.org_id == current_user.org_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    dataset_id = doc.mapped_dataset_id
    if dataset_id is None:
        fallback_ds = db.query(Dataset).filter(Dataset.org_id == current_user.org_id).first()
        if not fallback_ds:
            raise HTTPException(status_code=400, detail="Map this document to a dataset (or create one first) before converting to a report.")
        dataset_id = fallback_ds.id
    extracted = _extract_structured(doc.extracted_text)
    report = ReportDefinition(
        org_id=current_user.org_id,
        owner_id=current_user.id,
        name=payload.report_title or f"Report: {doc.title}",
        description=doc.summary or f"Generated from ingested document #{doc.id}",
        report_type="document_summary",
        dataset_id=dataset_id,
        config_json={"source_document_id": doc.id, "extracted": extracted, "sections": ["summary", "entities", "tables"]},
        status="draft",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"report_id": report.id, "name": report.name, "doc_id": doc.id, "extracted_summary": extracted}

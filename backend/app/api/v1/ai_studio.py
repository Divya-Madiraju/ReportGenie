"""AI Report Studio API: prompt-to-report generation, versioning, regeneration, and multi-format export."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.core.config import settings
from app.db.session import get_db
from app.models import AIReportDraft, DataAccessEvent, Dataset, User
from app.services.ai_provider import list_provider_statuses
from app.services.ai_report_studio import build_ai_report_payload
from app.services.exporters.exporter import export_report
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/ai-studio", tags=["AI Report Studio"])


class GenerateDraftIn(BaseModel):
    dataset_id: int
    title: str = Field(min_length=2, max_length=220)
    prompt: str = Field(min_length=4, max_length=1500)
    provider: str = "local_deterministic"


class RegenerateDraftIn(BaseModel):
    prompt: Optional[str] = None
    provider: str = "local_deterministic"


def _serialize_draft(d: AIReportDraft) -> dict:
    return {
        "id": d.id,
        "dataset_id": d.dataset_id,
        "title": d.title,
        "prompt": d.prompt,
        "provider": d.provider,
        "version": d.version,
        "executive_summary": d.executive_summary,
        "sections": d.sections_json,
        "kpis": d.kpis_json,
        "insights": d.insights_json,
        "recommendations": d.recommendations_json,
        "history": d.history_json,
        "created_at": d.created_at,
        "updated_at": d.updated_at,
    }


@router.get("/providers")
def get_providers(current_user: User = Depends(require_permission("analytics:read"))):
    return list_provider_statuses()


@router.get("/drafts")
def list_drafts(current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = (
        db.query(AIReportDraft)
        .filter(AIReportDraft.org_id == current_user.org_id)
        .order_by(AIReportDraft.updated_at.desc())
        .limit(100)
        .all()
    )
    return [_serialize_draft(d) for d in rows]


@router.post("/drafts", status_code=status.HTTP_201_CREATED)
def generate_draft(
    payload: GenerateDraftIn,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    gen = build_ai_report_payload(payload.prompt, ds.name, records, payload.provider)

    draft = AIReportDraft(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        title=payload.title,
        prompt=payload.prompt,
        provider=gen["provider"],
        version=1,
        executive_summary=gen["executive_summary"],
        sections_json=gen["sections"],
        kpis_json=gen["kpis"],
        insights_json=gen["insights"],
        recommendations_json=gen["recommendations"],
        history_json=[{"version": 1, "prompt": payload.prompt, "provider": gen["provider"], "ts": datetime.now(timezone.utc).isoformat()}],
        created_by=current_user.id,
    )
    db.add(draft)
    db.add(DataAccessEvent(
        org_id=current_user.org_id, user_id=current_user.id, user_email=current_user.email,
        resource_type="dataset", resource_id=str(ds.id), operation="ai_report_generate", row_count=len(records),
    ))
    db.commit()
    db.refresh(draft)
    record_audit(db, current_user, "ai_studio.generate", "ai_report_draft", draft.id, {"provider": gen["provider"], "fallback": gen["fallback_used"]})
    out = _serialize_draft(draft)
    out["fallback_used"] = gen["fallback_used"]
    return out


@router.post("/drafts/{draft_id}/regenerate")
def regenerate_draft(
    draft_id: int,
    payload: RegenerateDraftIn,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    draft = db.query(AIReportDraft).filter(AIReportDraft.id == draft_id, AIReportDraft.org_id == current_user.org_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="AI report draft not found.")
    ds = db.query(Dataset).filter(Dataset.id == draft.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Linked dataset not found.")
    new_prompt = (payload.prompt or draft.prompt).strip()
    gen = build_ai_report_payload(new_prompt, ds.name, load_dataset_records(db, ds), payload.provider)
    draft.version += 1
    draft.prompt = new_prompt
    draft.provider = gen["provider"]
    draft.executive_summary = gen["executive_summary"]
    draft.sections_json = gen["sections"]
    draft.kpis_json = gen["kpis"]
    draft.insights_json = gen["insights"]
    draft.recommendations_json = gen["recommendations"]
    hist = list(draft.history_json or [])
    hist.append({"version": draft.version, "prompt": new_prompt, "provider": gen["provider"], "ts": datetime.now(timezone.utc).isoformat()})
    draft.history_json = hist
    db.commit()
    db.refresh(draft)
    return _serialize_draft(draft)


@router.post("/drafts/{draft_id}/export")
def export_draft(
    draft_id: int,
    output_format: str = "pdf",
    current_user: User = Depends(require_permission("reports:export")),
    db: Session = Depends(get_db),
):
    draft = db.query(AIReportDraft).filter(AIReportDraft.id == draft_id, AIReportDraft.org_id == current_user.org_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="AI report draft not found.")
    fmt = output_format.lower().strip()
    if fmt not in {"pdf", "csv", "xlsx", "excel", "html", "json", "docx"}:
        raise HTTPException(status_code=400, detail=f"Unsupported export format '{output_format}'.")
    ext = "xlsx" if fmt == "excel" else fmt
    rows = [{"section": s["heading"], "content": s["content"]} for s in (draft.sections_json or [])]
    out_path = settings.storage_path / "exports" / f"ai_draft_{draft.id}_v{draft.version}_{uuid.uuid4().hex[:6]}.{ext}"
    export_report(
        report_name=draft.title,
        description=f"AI Report Studio v{draft.version} ({draft.provider})",
        columns=["section", "content"],
        rows=rows,
        kpis=draft.kpis_json or [],
        summary_text=draft.executive_summary,
        output_format=ext,
        output_path=out_path,
    )
    record_audit(db, current_user, "ai_studio.export", "ai_report_draft", draft.id, {"format": ext})
    return FileResponse(path=str(out_path), filename=out_path.name, media_type="application/octet-stream")

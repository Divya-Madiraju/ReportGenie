"""Report Builder CRUD, live preview, versioning, diff/restore, generation, and export downloads API."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.core.config import settings
from app.db.session import get_db
from app.models import Dataset, GeneratedReport, ReportDefinition, ReportExecutionLog, ReportVersion, User
from app.services.exporters.exporter import export_report
from app.services.ingestion_engine import load_dataset_records
from app.services.report_engine import diff_report_configs, execute_report_config

router = APIRouter(prefix="/reports", tags=["Reports & Builder"])


class ReportCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    dataset_id: int
    template_id: Optional[int] = None
    report_type: str = "tabular"
    industry: str = "enterprise"
    description: str = ""
    config: Dict[str, Any] = {}
    allowed_roles: List[str] = []


class ReportUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    report_type: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    change_note: str = "Updated report configuration"
    allowed_roles: Optional[List[str]] = None


class GenerateRequest(BaseModel):
    output_format: str = "pdf"
    period_label: str = "on_demand"
    summary_text: str = ""


class PreviewConfigRequest(BaseModel):
    dataset_id: int
    config: Dict[str, Any] = {}


def _serialize_report(r: ReportDefinition) -> Dict[str, Any]:
    return {
        "id": r.id,
        "org_id": r.org_id,
        "dataset_id": r.dataset_id,
        "template_id": r.template_id,
        "name": r.name,
        "report_type": r.report_type,
        "industry": r.industry,
        "description": r.description,
        "config": r.config_json,
        "status": r.status,
        "current_version": r.current_version,
        "allowed_roles": r.allowed_roles_json,
        "owner_id": r.owner_id,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
    }


def _check_role_access(report: ReportDefinition, user: User) -> None:
    if user.role in {"super_admin", "org_admin"}:
        return
    if report.allowed_roles_json and user.role not in report.allowed_roles_json:
        raise HTTPException(status_code=403, detail="Your role is not authorized to access this report.")


@router.get("")
def list_reports(
    report_type: Optional[str] = None,
    industry: Optional[str] = None,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ReportDefinition).filter(ReportDefinition.org_id == current_user.org_id)
    if report_type:
        q = q.filter(ReportDefinition.report_type == report_type)
    if industry:
        q = q.filter(ReportDefinition.industry == industry)
    return [_serialize_report(r) for r in q.order_by(ReportDefinition.updated_at.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreate,
    request: Request,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    report = ReportDefinition(
        org_id=current_user.org_id,
        dataset_id=payload.dataset_id,
        template_id=payload.template_id,
        name=payload.name,
        report_type=payload.report_type,
        industry=payload.industry,
        description=payload.description,
        config_json=payload.config,
        owner_id=current_user.id,
        allowed_roles_json=payload.allowed_roles,
    )
    db.add(report)
    db.flush()
    db.add(
        ReportVersion(
            report_id=report.id,
            version=1,
            config_json=payload.config,
            change_note="Initial version",
            created_by=current_user.id,
        )
    )
    db.commit()
    db.refresh(report)
    record_audit(db, current_user, "report.create", "report", report.id, {"name": report.name}, request)
    return _serialize_report(report)


@router.post("/preview")
def preview_report(
    payload: PreviewConfigRequest,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    records = load_dataset_records(db, ds)
    return execute_report_config(records, payload.config)


@router.get("/history")
def list_generated_reports(
    limit: int = 50,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(GeneratedReport)
        .filter(GeneratedReport.org_id == current_user.org_id)
        .order_by(GeneratedReport.created_at.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        {
            "id": g.id,
            "report_id": g.report_id,
            "report_version": g.report_version,
            "output_format": g.output_format,
            "period_label": g.period_label,
            "file_size_bytes": g.file_size_bytes,
            "row_count": g.row_count,
            "status": g.status,
            "summary_text": g.summary_text,
            "download_url": f"/api/v1/reports/exports/{g.id}/download",
            "created_at": g.created_at,
        }
        for g in rows
    ]


@router.get("/exports/{generated_id}/download")
def download_generated_report(
    generated_id: int,
    current_user: User = Depends(require_permission("reports:export")),
    db: Session = Depends(get_db),
):
    gen = (
        db.query(GeneratedReport)
        .filter(GeneratedReport.id == generated_id, GeneratedReport.org_id == current_user.org_id)
        .first()
    )
    if not gen or not gen.file_path:
        raise HTTPException(status_code=404, detail="Generated report not found.")
    p = Path(gen.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Export file missing from storage.")
    return FileResponse(path=str(p), filename=p.name, media_type="application/octet-stream")


@router.get("/{report_id}")
def get_report(
    report_id: int,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    _check_role_access(report, current_user)
    return _serialize_report(report)


@router.patch("/{report_id}")
def update_report(
    report_id: int,
    payload: ReportUpdate,
    request: Request,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    if payload.name is not None:
        report.name = payload.name
    if payload.description is not None:
        report.description = payload.description
    if payload.report_type is not None:
        report.report_type = payload.report_type
    if payload.allowed_roles is not None:
        report.allowed_roles_json = payload.allowed_roles
    if payload.config is not None:
        report.config_json = payload.config
        report.current_version += 1
        db.add(
            ReportVersion(
                report_id=report.id,
                version=report.current_version,
                config_json=payload.config,
                change_note=payload.change_note,
                created_by=current_user.id,
            )
        )
    db.commit()
    db.refresh(report)
    record_audit(db, current_user, "report.update", "report", report.id, {"version": report.current_version}, request)
    return _serialize_report(report)


@router.post("/{report_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_report(
    report_id: int,
    request: Request,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    src = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Report not found.")
    copy = ReportDefinition(
        org_id=src.org_id,
        dataset_id=src.dataset_id,
        template_id=src.template_id,
        name=f"{src.name} (Copy)",
        report_type=src.report_type,
        industry=src.industry,
        description=src.description,
        config_json=dict(src.config_json),
        owner_id=current_user.id,
        allowed_roles_json=list(src.allowed_roles_json),
    )
    db.add(copy)
    db.flush()
    db.add(ReportVersion(report_id=copy.id, version=1, config_json=dict(src.config_json), change_note=f"Duplicated from report #{src.id}", created_by=current_user.id))
    db.commit()
    db.refresh(copy)
    record_audit(db, current_user, "report.duplicate", "report", copy.id, {"source_id": src.id}, request)
    return _serialize_report(copy)


@router.get("/{report_id}/versions")
def list_versions(
    report_id: int,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    rows = db.query(ReportVersion).filter(ReportVersion.report_id == report.id).order_by(ReportVersion.version.desc()).all()
    return [
        {
            "version": v.version,
            "change_note": v.change_note,
            "approval_status": v.approval_status,
            "config": v.config_json,
            "created_at": v.created_at,
        }
        for v in rows
    ]


@router.get("/{report_id}/versions/diff")
def diff_versions(
    report_id: int,
    from_version: int,
    to_version: int,
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    va = db.query(ReportVersion).filter(ReportVersion.report_id == report.id, ReportVersion.version == from_version).first()
    vb = db.query(ReportVersion).filter(ReportVersion.report_id == report.id, ReportVersion.version == to_version).first()
    if not va or not vb:
        raise HTTPException(status_code=404, detail="One or both versions not found.")
    return diff_report_configs(va.config_json, vb.config_json)


@router.post("/{report_id}/versions/{version}/restore")
def restore_version(
    report_id: int,
    version: int,
    request: Request,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    report = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    target = db.query(ReportVersion).filter(ReportVersion.report_id == report.id, ReportVersion.version == version).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target version not found.")
    report.config_json = dict(target.config_json)
    report.current_version += 1
    db.add(ReportVersion(report_id=report.id, version=report.current_version, config_json=dict(target.config_json), change_note=f"Restored from v{version}", created_by=current_user.id))
    db.commit()
    db.refresh(report)
    record_audit(db, current_user, "report.restore_version", "report", report.id, {"restored_from": version}, request)
    return _serialize_report(report)


@router.post("/{report_id}/generate")
def generate_report(
    report_id: int,
    payload: GenerateRequest,
    request: Request,
    current_user: User = Depends(require_permission("reports:export")),
    db: Session = Depends(get_db),
):
    t0 = time.perf_counter()
    report = db.query(ReportDefinition).filter(ReportDefinition.id == report_id, ReportDefinition.org_id == current_user.org_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    _check_role_access(report, current_user)
    ds = db.get(Dataset, report.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Source dataset missing.")

    records = load_dataset_records(db, ds)
    result = execute_report_config(records, report.config_json)
    summary = payload.summary_text or f"Automated {report.report_type} report generated from '{ds.name}' covering {result['total_rows']} processed records."

    fmt = payload.output_format.lower().strip()
    ext = "xlsx" if fmt in {"xlsx", "excel"} else fmt
    safe_slug = "".join(ch if ch.isalnum() else "_" for ch in report.name.lower())[:40]
    out_file = settings.storage_path / "exports" / f"{safe_slug}_v{report.current_version}_{uuid.uuid4().hex[:8]}.{ext}"

    try:
        export_report(
            report_name=report.name,
            description=report.description,
            columns=result["columns"],
            rows=result["rows"],
            kpis=result["kpis"],
            summary_text=summary,
            output_format=fmt,
            output_path=out_file,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    duration_ms = int((time.perf_counter() - t0) * 1000)
    size_bytes = out_file.stat().st_size if out_file.exists() else 0

    gen = GeneratedReport(
        org_id=current_user.org_id,
        report_id=report.id,
        report_version=report.current_version,
        output_format=ext,
        period_label=payload.period_label,
        file_path=str(out_file),
        file_size_bytes=size_bytes,
        row_count=result["total_rows"],
        status="completed",
        summary_text=summary,
        generated_by=current_user.id,
    )
    db.add(gen)
    db.add(ReportExecutionLog(org_id=current_user.org_id, report_id=report.id, status="completed", output_format=ext, duration_ms=duration_ms))
    db.commit()
    db.refresh(gen)
    record_audit(db, current_user, "report.generate", "generated_report", gen.id, {"format": ext, "rows": result["total_rows"]}, request)
    return {
        "id": gen.id,
        "report_id": report.id,
        "output_format": ext,
        "file_size_bytes": size_bytes,
        "row_count": result["total_rows"],
        "duration_ms": duration_ms,
        "summary_text": summary,
        "kpis": result["kpis"],
        "download_url": f"/api/v1/reports/exports/{gen.id}/download",
    }

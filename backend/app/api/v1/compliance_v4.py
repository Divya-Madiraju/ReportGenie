"""Enterprise Audit, Data Access Logs & Compliance Export API (v4.0).

Provides append-only application-level audit visibility, auth/export/admin search,
and integrity-hashed compliance export packages (does not imply legal certification).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import AuditLog, ComplianceExportLog, DataAccessEvent, GeneratedReport, User

router = APIRouter(prefix="/compliance", tags=["Audit & Compliance"])


@router.get("/summary")
def compliance_summary(current_user: User = Depends(require_permission("audit:read")), db: Session = Depends(get_db)):
    oid = current_user.org_id
    return {
        "total_audit_events": db.query(AuditLog).filter(AuditLog.org_id == oid).count(),
        "auth_events": db.query(AuditLog).filter(AuditLog.org_id == oid, AuditLog.action.like("auth.%")).count(),
        "admin_events": db.query(AuditLog).filter(AuditLog.org_id == oid, AuditLog.resource_type.in_(["user", "organization", "rls_policy", "column_permission"])).count(),
        "data_access_events": db.query(DataAccessEvent).filter(DataAccessEvent.org_id == oid).count(),
        "exports_generated": db.query(GeneratedReport).filter(GeneratedReport.org_id == oid).count(),
        "compliance_exports_run": db.query(ComplianceExportLog).filter(ComplianceExportLog.org_id == oid).count(),
        "notice": "Application-level append-only audit visibility. Does not represent formal legal/regulatory certification.",
    }


@router.get("/data-access-logs")
def list_data_access_logs(
    resource_type: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    q = db.query(DataAccessEvent).filter(DataAccessEvent.org_id == current_user.org_id)
    if resource_type:
        q = q.filter(DataAccessEvent.resource_type == resource_type)
    rows = q.order_by(DataAccessEvent.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id, "user_email": r.user_email, "resource_type": r.resource_type,
            "resource_id": r.resource_id, "operation": r.operation, "row_count": r.row_count,
            "classification": r.classification, "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/audit-search")
def search_audit(
    action: Optional[str] = None,
    user_email: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).filter(AuditLog.org_id == current_user.org_id)
    if action:
        q = q.filter(AuditLog.action.contains(action))
    if user_email:
        q = q.filter(AuditLog.user_email.contains(user_email))
    rows = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {"id": r.id, "user_email": r.user_email, "action": r.action, "resource_type": r.resource_type, "resource_id": r.resource_id, "ip_address": r.ip_address, "details": r.details_json, "created_at": r.created_at}
        for r in rows
    ]


@router.post("/export")
def export_compliance_bundle(
    export_format: str = "json",
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    oid = current_user.org_id
    audits = db.query(AuditLog).filter(AuditLog.org_id == oid).order_by(AuditLog.created_at.desc()).limit(500).all()
    records = [
        {"id": a.id, "user_email": a.user_email, "action": a.action, "resource_type": a.resource_type, "resource_id": a.resource_id, "created_at": a.created_at.isoformat()}
        for a in audits
    ]
    fmt = export_format.lower()
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["id", "user_email", "action", "resource_type", "resource_id", "created_at"])
        writer.writeheader()
        writer.writerows(records)
        raw = buf.getvalue().encode("utf-8")
        media = "text/csv"
        fname = "reportgenie_compliance_audit.csv"
    else:
        raw = json.dumps({"org_id": oid, "record_count": len(records), "events": records}, indent=2).encode("utf-8")
        media = "application/json"
        fname = "reportgenie_compliance_audit.json"
        fmt = "json"

    digest = hashlib.sha256(raw).hexdigest()
    db.add(ComplianceExportLog(org_id=oid, requested_by_email=current_user.email, export_format=fmt, record_count=len(records), checksum_sha256=digest))
    db.commit()
    return Response(content=raw, media_type=media, headers={"Content-Disposition": f'attachment; filename="{fname}"', "X-Checksum-SHA256": digest})

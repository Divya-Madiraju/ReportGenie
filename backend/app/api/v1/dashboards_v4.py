"""Dashboard v4.0 versioning, restore, and exportable SHA-256 snapshot API."""

from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import Dashboard, DashboardSnapshot, DashboardVersion, DashboardWidget, User

router = APIRouter(prefix="/dashboards-v4", tags=["Dashboard Versioning & Snapshots"])


class SaveVersionIn(BaseModel):
    label: str = "Manual checkpoint"


class SnapshotIn(BaseModel):
    name: str = "Dashboard Export Snapshot"


@router.get("/{dashboard_id}/versions")
def list_versions(dashboard_id: int, current_user: User = Depends(require_permission("dashboards:read")), db: Session = Depends(get_db)):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    rows = db.query(DashboardVersion).filter(DashboardVersion.dashboard_id == dash.id).order_by(DashboardVersion.version.desc()).all()
    return [
        {"version": v.version, "label": v.label, "widget_count": len(v.widgets_snapshot_json or []), "created_at": v.created_at}
        for v in rows
    ]


@router.post("/{dashboard_id}/versions", status_code=status.HTTP_201_CREATED)
def save_version(dashboard_id: int, payload: SaveVersionIn, current_user: User = Depends(require_permission("dashboards:write")), db: Session = Depends(get_db)):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    latest = db.query(DashboardVersion).filter(DashboardVersion.dashboard_id == dash.id).order_by(DashboardVersion.version.desc()).first()
    next_ver = (latest.version + 1) if latest else 1
    snap_widgets = [
        {
            "dataset_id": w.dataset_id, "title": w.title, "widget_type": w.widget_type,
            "config_json": w.config_json, "position_x": w.position_x, "position_y": w.position_y,
            "width": w.width, "height": w.height,
        }
        for w in dash.widgets
    ]
    ver = DashboardVersion(
        org_id=current_user.org_id, dashboard_id=dash.id, version=next_ver,
        label=payload.label, widgets_snapshot_json=snap_widgets, filters_json=dash.filters_json or {},
        created_by=current_user.id,
    )
    db.add(ver)
    db.commit()
    record_audit(db, current_user, "dashboard.version_save", "dashboard", dash.id, {"version": next_ver})
    return {"dashboard_id": dash.id, "version": next_ver, "widget_count": len(snap_widgets)}


@router.post("/{dashboard_id}/versions/{version}/restore")
def restore_version(dashboard_id: int, version: int, current_user: User = Depends(require_permission("dashboards:write")), db: Session = Depends(get_db)):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    target = db.query(DashboardVersion).filter(DashboardVersion.dashboard_id == dash.id, DashboardVersion.version == version).first()
    if not target:
        raise HTTPException(status_code=404, detail="Dashboard version not found.")
    db.query(DashboardWidget).filter(DashboardWidget.dashboard_id == dash.id).delete()
    for w in target.widgets_snapshot_json or []:
        db.add(DashboardWidget(dashboard_id=dash.id, **w))
    dash.filters_json = target.filters_json or {}
    db.commit()
    record_audit(db, current_user, "dashboard.version_restore", "dashboard", dash.id, {"restored_version": version})
    return {"dashboard_id": dash.id, "restored_version": version, "widget_count": len(target.widgets_snapshot_json or [])}


@router.post("/{dashboard_id}/snapshots", status_code=status.HTTP_201_CREATED)
def export_snapshot(dashboard_id: int, payload: SnapshotIn, current_user: User = Depends(require_permission("dashboards:read")), db: Session = Depends(get_db)):
    dash = db.query(Dashboard).filter(Dashboard.id == dashboard_id, Dashboard.org_id == current_user.org_id).first()
    if not dash:
        raise HTTPException(status_code=404, detail="Dashboard not found.")
    body = {
        "dashboard": {"id": dash.id, "name": dash.name, "category": dash.category},
        "widgets": [{"title": w.title, "widget_type": w.widget_type, "config": w.config_json} for w in dash.widgets],
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
    snap = DashboardSnapshot(org_id=current_user.org_id, dashboard_id=dash.id, name=payload.name, payload_json=body, checksum_sha256=digest, created_by=current_user.id)
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return {"id": snap.id, "checksum_sha256": digest, "payload": body}


@router.get("/{dashboard_id}/snapshots")
def list_snapshots(dashboard_id: int, current_user: User = Depends(require_permission("dashboards:read")), db: Session = Depends(get_db)):
    rows = (
        db.query(DashboardSnapshot)
        .filter(DashboardSnapshot.dashboard_id == dashboard_id, DashboardSnapshot.org_id == current_user.org_id)
        .order_by(DashboardSnapshot.created_at.desc())
        .all()
    )
    return [{"id": s.id, "name": s.name, "checksum_sha256": s.checksum_sha256[:16], "created_at": s.created_at} for s in rows]

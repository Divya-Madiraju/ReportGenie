"""Industry-specific reporting packs API (one-click provisioning of vertical datasets)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.connectors.base import _infer_value_type
from app.db.session import get_db
from app.models import ReportDefinition, ReportVersion, User
from app.services.industry_service import INDUSTRY_PACKS, generate_synthetic_dataset
from app.services.ingestion_engine import ensure_dataset, save_dataset_version
from app.services.quality_engine import compute_dataset_profile

router = APIRouter(prefix="/industry", tags=["Industry Reporting Packs"])


@router.get("/packs")
def list_packs(current_user: User = Depends(require_permission("reports:read"))):
    return [{"id": k, **v} for k, v in INDUSTRY_PACKS.items()]


@router.post("/packs/{industry_id}/provision")
def provision_pack(
    industry_id: str,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    if industry_id not in INDUSTRY_PACKS:
        raise HTTPException(status_code=404, detail=f"Unknown industry pack '{industry_id}'.")
    pack = INDUSTRY_PACKS[industry_id]
    rows = generate_synthetic_dataset(industry_id)
    ds = ensure_dataset(db, current_user.org_id, pack["dataset_name"], None, pack["category"], current_user.id)
    keys = list(rows[0].keys())
    schema = [{"name": k, "type": _infer_value_type([r.get(k) for r in rows[:80]])} for k in keys]
    save_dataset_version(db, ds, rows, schema, f"Provisioned {pack['name']} synthetic pack", current_user.id)
    prof = compute_dataset_profile(rows, ds.last_refreshed_at)
    ds.quality_score = prof["overall_score"]

    # Create a starter report definition for this industry pack
    num_col = next((c["name"] for c in schema if c["type"] in {"integer", "float"}), keys[-1])
    cat_col = next((c["name"] for c in schema if c["type"] == "string"), keys[0])
    rep = ReportDefinition(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        name=pack["reports"][0],
        report_type=industry_id,
        industry=industry_id,
        description=pack["description"],
        config_json={
            "columns": keys,
            "group_by": [cat_col],
            "aggregations": {num_col: "sum"},
            "sort_by": num_col,
            "sort_asc": False,
            "chart": {"x_axis": cat_col, "y_axis": num_col},
        },
        owner_id=current_user.id,
    )
    db.add(rep)
    db.flush()
    db.add(ReportVersion(report_id=rep.id, version=1, config_json=rep.config_json, change_note="Provisioned from industry pack", created_by=current_user.id))
    db.commit()
    record_audit(db, current_user, "industry.provision", "dataset", ds.id, {"industry": industry_id})
    return {
        "industry": industry_id,
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        "rows_created": len(rows),
        "starter_report_id": rep.id,
        "starter_report_name": rep.name,
    }

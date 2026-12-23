"""Connector SDK Certification & Toolkit API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.connectors.registry import registry
from app.connectors.sdk_kit import certify_connector
from app.db.session import get_db
from app.models import ConnectorCertification, User

router = APIRouter(prefix="/connector-sdk", tags=["Connector SDK"])


@router.post("/certify/{source_type}")
def run_certification(source_type: str, current_user: User = Depends(require_permission("datasources:read")), db: Session = Depends(get_db)):
    try:
        res = certify_connector(source_type)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    row = ConnectorCertification(
        source_type=source_type, passed=res["passed"],
        checks_passed=res["checks_passed"], checks_total=res["checks_total"],
        report_json=res,
    )
    db.add(row)
    db.commit()
    return res


@router.post("/certify-all")
def certify_all_connectors(current_user: User = Depends(require_permission("datasources:read")), db: Session = Depends(get_db)):
    results = []
    for item in registry.list_catalog():
        res = certify_connector(item["source_type"])
        db.add(ConnectorCertification(source_type=res["source_type"], passed=res["passed"], checks_passed=res["checks_passed"], checks_total=res["checks_total"], report_json=res))
        results.append(res)
    db.commit()
    return {"total": len(results), "all_passed": all(r["passed"] for r in results), "results": results}


@router.get("/health")
def connector_health_summary(
    current_user: User = Depends(require_permission("datasources:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ConnectorCertification).order_by(ConnectorCertification.id.desc()).limit(200).all()
    agg = {}
    for r in rows:
        entry = agg.setdefault(r.source_type, {"source_type": r.source_type, "runs": 0, "passed_runs": 0, "latest_passed": r.passed})
        entry["runs"] += 1
        if r.passed:
            entry["passed_runs"] += 1
    items = [
        {**v, "pass_rate_pct": round((v["passed_runs"] / max(1, v["runs"])) * 100.0, 2)}
        for v in agg.values()
    ]
    return {"connectors_tracked": len(items), "summary": sorted(items, key=lambda x: x["source_type"])}

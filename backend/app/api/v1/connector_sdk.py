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

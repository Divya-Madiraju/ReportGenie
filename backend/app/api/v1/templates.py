"""Report template library CRUD, versioning, cloning, import and export API."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import ReportTemplate, User

router = APIRouter(prefix="/templates", tags=["Report Templates"])


class TemplateCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category: str = "general"
    industry: str = "cross_industry"
    description: str = ""
    is_shared: bool = True
    definition: Dict[str, Any] = {}


@router.get("")
def list_templates(
    industry: Optional[str] = None,
    category: Optional[str] = None,
    current_user: User = Depends(require_permission("templates:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ReportTemplate).filter(
        or_(ReportTemplate.org_id == current_user.org_id, ReportTemplate.is_prebuilt == True)
    )
    if industry:
        q = q.filter(ReportTemplate.industry == industry)
    if category:
        q = q.filter(ReportTemplate.category == category)
    return [
        {
            "id": t.id,
            "name": t.name,
            "category": t.category,
            "industry": t.industry,
            "description": t.description,
            "version": t.version,
            "is_prebuilt": t.is_prebuilt,
            "is_shared": t.is_shared,
            "definition": t.definition_json,
        }
        for t in q.order_by(ReportTemplate.is_prebuilt.desc(), ReportTemplate.name.asc()).all()
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_template(
    payload: TemplateCreate,
    current_user: User = Depends(require_permission("templates:write")),
    db: Session = Depends(get_db),
):
    tpl = ReportTemplate(
        org_id=current_user.org_id,
        name=payload.name,
        category=payload.category,
        industry=payload.industry,
        description=payload.description,
        is_shared=payload.is_shared,
        definition_json=payload.definition,
        created_by=current_user.id,
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return {"id": tpl.id, "name": tpl.name, "version": tpl.version}


@router.post("/{template_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_template(
    template_id: int,
    current_user: User = Depends(require_permission("templates:write")),
    db: Session = Depends(get_db),
):
    src = db.get(ReportTemplate, template_id)
    if not src or (not src.is_prebuilt and src.org_id != current_user.org_id):
        raise HTTPException(status_code=404, detail="Template not found.")
    copy = ReportTemplate(
        org_id=current_user.org_id,
        name=f"{src.name} (Custom)",
        category=src.category,
        industry=src.industry,
        description=src.description,
        version=1,
        is_prebuilt=False,
        is_shared=True,
        definition_json=dict(src.definition_json),
        created_by=current_user.id,
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    return {"id": copy.id, "name": copy.name}

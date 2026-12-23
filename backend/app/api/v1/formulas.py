"""Formula & Expression Engine API: autocomplete catalog, AST validation, sandbox evaluation, saved formulas, cycle check."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import Dataset, SavedFormula, User
from app.services.formula_engine import (
    FUNCTION_CATALOG,
    detect_circular_dependencies,
    evaluate_expression,
    parse_and_validate,
)
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/formulas", tags=["Formula & Expression Engine"])


class FormulaValidateIn(BaseModel):
    expression: str


class FormulaEvalIn(BaseModel):
    expression: str
    context: Dict[str, Any] = {}
    dataset_id: Optional[int] = None
    limit: int = 20


class FormulaSaveIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    expression: str
    description: str = ""
    dataset_id: Optional[int] = None


@router.get("/functions")
def list_functions(current_user: User = Depends(require_permission("reports:read"))):
    return FUNCTION_CATALOG


@router.post("/validate")
def validate_formula(payload: FormulaValidateIn, current_user: User = Depends(require_permission("reports:read"))):
    return parse_and_validate(payload.expression)


@router.post("/evaluate")
def evaluate_formula(payload: FormulaEvalIn, current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    check = parse_and_validate(payload.expression)
    if not check["valid"]:
        raise HTTPException(status_code=400, detail=check["error"])
    try:
        if payload.dataset_id:
            ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
            if not ds:
                raise HTTPException(status_code=404, detail="Dataset not found.")
            rows = load_dataset_records(db, ds, limit=min(payload.limit, 100))
            computed = [{"row": i + 1, "value": evaluate_expression(payload.expression, r)} for i, r in enumerate(rows)]
            return {"valid": True, "dependencies": check["dependencies"], "results": computed}
        val = evaluate_expression(payload.expression, payload.context)
        return {"valid": True, "dependencies": check["dependencies"], "value": val}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Evaluation error: {exc}") from exc


@router.get("")
def list_saved_formulas(current_user: User = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    rows = db.query(SavedFormula).filter(SavedFormula.org_id == current_user.org_id).order_by(SavedFormula.created_at.desc()).all()
    dep_map = {r.name: r.dependencies_json for r in rows}
    cycles = detect_circular_dependencies(dep_map)
    return {
        "formulas": [
            {"id": r.id, "name": r.name, "expression": r.expression, "description": r.description, "dataset_id": r.dataset_id, "dependencies": r.dependencies_json}
            for r in rows
        ],
        "circular_dependencies": cycles,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def save_formula(payload: FormulaSaveIn, current_user: User = Depends(require_permission("reports:write")), db: Session = Depends(get_db)):
    check = parse_and_validate(payload.expression)
    if not check["valid"]:
        raise HTTPException(status_code=400, detail=check["error"])
    existing = db.query(SavedFormula).filter(SavedFormula.org_id == current_user.org_id).all()
    dep_map = {r.name: r.dependencies_json for r in existing}
    dep_map[payload.name] = check["dependencies"]
    cycles = detect_circular_dependencies(dep_map)
    if payload.name in cycles:
        raise HTTPException(status_code=400, detail=f"Circular dependency detected involving: {', '.join(cycles)}")
    row = SavedFormula(
        org_id=current_user.org_id, dataset_id=payload.dataset_id, name=payload.name,
        expression=payload.expression, description=payload.description,
        dependencies_json=check["dependencies"], created_by=current_user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name, "dependencies": row.dependencies_json}

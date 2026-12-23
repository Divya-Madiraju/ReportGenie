"""Enterprise Data Catalog, schema registry, table/column lineage, and business glossary API."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import CatalogEntry, Dataset, DatasetSchema, GlossaryTerm, LineageEdge, ReportDefinition, User

router = APIRouter(prefix="/catalog", tags=["Data Catalog & Lineage"])


class CatalogUpsert(BaseModel):
    dataset_id: int
    business_name: str
    description: str = ""
    owner_email: str = ""
    domain: str = "analytics"
    classification: str = "internal"
    sensitivity_tags: List[str] = []
    glossary_terms: List[str] = []
    certified: bool = False


class LineageEdgeIn(BaseModel):
    upstream_type: str
    upstream_id: str
    upstream_column: str = ""
    downstream_type: str
    downstream_id: str
    downstream_column: str = ""
    transformation: str = ""


class GlossaryTermIn(BaseModel):
    term: str = Field(min_length=2, max_length=150)
    definition: str = Field(min_length=4)
    domain: str = "general"
    owner_email: str = ""
    synonyms: List[str] = []


@router.get("/search")
def search_catalog(
    q: str = "",
    domain: Optional[str] = None,
    classification: Optional[str] = None,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    datasets = db.query(Dataset).filter(Dataset.org_id == current_user.org_id).all()
    entries = {e.dataset_id: e for e in db.query(CatalogEntry).filter(CatalogEntry.org_id == current_user.org_id).all()}
    low_q = q.lower().strip()
    results = []
    for ds in datasets:
        ce = entries.get(ds.id)
        schema = db.query(DatasetSchema).filter(DatasetSchema.dataset_id == ds.id, DatasetSchema.version == ds.current_version).first()
        cols = schema.columns_json if schema else []
        bname = ce.business_name if ce else ds.name
        dom = ce.domain if ce else ds.category
        cls = ce.classification if ce else "internal"
        if domain and dom != domain:
            continue
        if classification and cls != classification:
            continue
        hay = " ".join([bname, ds.description, dom, " ".join(c["name"] for c in cols)]).lower()
        if low_q and low_q not in hay:
            continue
        results.append({
            "dataset_id": ds.id,
            "business_name": bname,
            "description": ce.description if ce else ds.description,
            "owner_email": ce.owner_email if ce else "",
            "domain": dom,
            "classification": cls,
            "sensitivity_tags": ce.sensitivity_tags_json if ce else [],
            "glossary_terms": ce.glossary_terms_json if ce else [],
            "certified": ce.certified if ce else False,
            "row_count": ds.row_count,
            "quality_score": ds.quality_score,
            "schema": cols,
        })
    return results


@router.post("/entries")
def upsert_catalog_entry(payload: CatalogUpsert, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    existing = db.query(CatalogEntry).filter(CatalogEntry.org_id == current_user.org_id, CatalogEntry.dataset_id == ds.id).first()
    if existing:
        existing.business_name = payload.business_name
        existing.description = payload.description
        existing.owner_email = payload.owner_email
        existing.domain = payload.domain
        existing.classification = payload.classification
        existing.sensitivity_tags_json = payload.sensitivity_tags
        existing.glossary_terms_json = payload.glossary_terms
        existing.certified = payload.certified
        entry = existing
    else:
        entry = CatalogEntry(
            org_id=current_user.org_id, dataset_id=ds.id, business_name=payload.business_name,
            description=payload.description, owner_email=payload.owner_email, domain=payload.domain,
            classification=payload.classification, sensitivity_tags_json=payload.sensitivity_tags,
            glossary_terms_json=payload.glossary_terms, certified=payload.certified,
        )
        db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"id": entry.id, "dataset_id": ds.id, "certified": entry.certified}


@router.get("/lineage")
def get_lineage_graph(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    edges = db.query(LineageEdge).filter(LineageEdge.org_id == current_user.org_id).all()
    explicit = [
        {
            "id": e.id,
            "upstream": f"{e.upstream_type}:{e.upstream_id}",
            "upstream_column": e.upstream_column,
            "downstream": f"{e.downstream_type}:{e.downstream_id}",
            "downstream_column": e.downstream_column,
            "transformation": e.transformation,
        }
        for e in edges
    ]
    # Also auto-derive live lineage from Datasets -> Reports & DataSources -> Datasets
    derived = []
    for ds in db.query(Dataset).filter(Dataset.org_id == current_user.org_id).all():
        if ds.data_source_id:
            derived.append({"upstream": f"datasource:{ds.data_source_id}", "downstream": f"dataset:{ds.name}", "transformation": "ingestion", "auto": True})
    for r in db.query(ReportDefinition).filter(ReportDefinition.org_id == current_user.org_id).all():
        ds = db.get(Dataset, r.dataset_id)
        if ds:
            derived.append({"upstream": f"dataset:{ds.name}", "downstream": f"report:{r.name}", "transformation": r.report_type, "auto": True})
    return {"explicit_edges": explicit, "derived_edges": derived}


@router.post("/lineage", status_code=status.HTTP_201_CREATED)
def add_lineage_edge(payload: LineageEdgeIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    edge = LineageEdge(org_id=current_user.org_id, **payload.model_dump())
    db.add(edge)
    db.commit()
    db.refresh(edge)
    return {"id": edge.id}


@router.get("/glossary")
def list_glossary(current_user: User = Depends(require_permission("datasets:read")), db: Session = Depends(get_db)):
    rows = db.query(GlossaryTerm).filter(GlossaryTerm.org_id == current_user.org_id).order_by(GlossaryTerm.term).all()
    return [{"id": t.id, "term": t.term, "definition": t.definition, "domain": t.domain, "owner_email": t.owner_email, "synonyms": t.synonyms_json} for t in rows]


@router.post("/glossary", status_code=status.HTTP_201_CREATED)
def add_glossary_term(payload: GlossaryTermIn, current_user: User = Depends(require_permission("datasets:write")), db: Session = Depends(get_db)):
    if db.query(GlossaryTerm).filter(GlossaryTerm.org_id == current_user.org_id, GlossaryTerm.term == payload.term).first():
        raise HTTPException(status_code=409, detail="Glossary term already exists.")
    t = GlossaryTerm(org_id=current_user.org_id, term=payload.term, definition=payload.definition, domain=payload.domain, owner_email=payload.owner_email, synonyms_json=payload.synonyms)
    db.add(t)
    db.commit()
    db.refresh(t)
    return {"id": t.id, "term": t.term}

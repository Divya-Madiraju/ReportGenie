"""Enterprise Knowledge Graph & Permission-Aware RAG API (v7.0).

Document indexing, deterministic entity/relationship extraction, hybrid TF-IDF +
keyword retrieval, strict tenant and role-level permission enforcement on every
retrieved document, version tracking, and NetworkX knowledge graph export.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import List, Optional

import networkx as nx
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import KnowledgeDocument, KnowledgeEntity, User

router = APIRouter(prefix="/knowledge", tags=["Enterprise Knowledge Graph & RAG"])


class KnowledgeDocIn(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    content: str = Field(min_length=12)
    source_ref: str = "manual"
    visibility: str = Field(default="org", pattern="^(org|restricted|private)$")
    allowed_roles: List[str] = []
    tags: List[str] = []


class KnowledgeSearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


def _is_authorized(doc: KnowledgeDocument, user: User) -> bool:
    if doc.org_id != user.org_id:
        return False
    if user.role in ("super_admin", "org_admin"):
        return True
    if doc.visibility == "org":
        return True
    if doc.visibility == "private":
        return doc.owner_user_id == user.id
    return user.role in (doc.allowed_roles_json or []) or doc.owner_user_id == user.id


def _extract_entities_and_relations(title: str, content: str) -> List[dict]:
    """Extract capitalized multi-word / domain entities and simple co-occurrence links."""
    raw = re.findall(r"\b[A-Z][a-zA-Z0-9_-]{2,}(?:\s+[A-Z][a-zA-Z0-9_-]{2,})?\b", f"{title}. {content}")
    stop = {"The", "This", "That", "With", "From", "Into", "For", "And", "Are", "Was", "Were", "Report", "Summary"}
    counts = Counter(e.strip() for e in raw if e.strip() not in stop)
    top_entities = [name for name, _ in counts.most_common(8)]
    extracted: List[dict] = []
    for i, ent in enumerate(top_entities):
        etype = "metric" if any(k in ent.lower() for k in ("revenue", "profit", "margin", "cost", "kpi", "churn", "sales")) else "concept"
        related = top_entities[i + 1] if i + 1 < len(top_entities) else ""
        extracted.append({
            "entity_name": ent[:160],
            "entity_type": etype,
            "related_to": related[:160],
            "relation_type": "co_occurs_with" if related else "indexed_in",
            "confidence": round(min(0.95, 0.65 + 0.05 * counts[ent]), 2),
        })
    return extracted


def _chunk_count(content: str, chunk_size: int = 400) -> int:
    return max(1, (len(content) + chunk_size - 1) // chunk_size)


@router.get("/documents")
def list_knowledge_documents(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.org_id == current_user.org_id)
        .order_by(KnowledgeDocument.updated_at.desc())
        .all()
    )
    return [
        {
            "id": d.id,
            "title": d.title,
            "source_ref": d.source_ref,
            "visibility": d.visibility,
            "allowed_roles": d.allowed_roles_json,
            "version": d.version,
            "chunk_count": d.chunk_count,
            "tags": d.tags_json,
            "created_at": d.created_at,
        }
        for d in rows
        if _is_authorized(d, current_user)
    ]


@router.post("/documents", status_code=status.HTTP_201_CREATED)
def index_knowledge_document(
    payload: KnowledgeDocIn,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    doc = KnowledgeDocument(
        org_id=current_user.org_id,
        owner_user_id=current_user.id,
        title=payload.title,
        source_ref=payload.source_ref,
        content=payload.content,
        visibility=payload.visibility,
        allowed_roles_json=payload.allowed_roles,
        version=1,
        tags_json=payload.tags,
        chunk_count=_chunk_count(payload.content),
    )
    db.add(doc)
    db.flush()

    extracted = _extract_entities_and_relations(payload.title, payload.content)
    for e in extracted:
        db.add(KnowledgeEntity(org_id=current_user.org_id, document_id=doc.id, **e))

    db.commit()
    db.refresh(doc)
    return {
        "id": doc.id,
        "title": doc.title,
        "visibility": doc.visibility,
        "version": doc.version,
        "chunk_count": doc.chunk_count,
        "entities_extracted": len(extracted),
    }


@router.post("/documents/{doc_id}/version", status_code=status.HTTP_201_CREATED)
def add_document_version(
    doc_id: int,
    payload: KnowledgeDocIn,
    current_user: User = Depends(require_permission("reports:write")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.id == doc_id, KnowledgeDocument.org_id == current_user.org_id)
        .first()
    )
    if not existing or not _is_authorized(existing, current_user):
        raise HTTPException(status_code=404, detail="Authorized knowledge document not found.")

    existing.title = payload.title
    existing.content = payload.content
    existing.visibility = payload.visibility
    existing.allowed_roles_json = payload.allowed_roles
    existing.tags_json = payload.tags
    existing.version += 1
    existing.chunk_count = _chunk_count(payload.content)

    db.query(KnowledgeEntity).filter(KnowledgeEntity.document_id == existing.id).delete()
    for e in _extract_entities_and_relations(payload.title, payload.content):
        db.add(KnowledgeEntity(org_id=current_user.org_id, document_id=existing.id, **e))
    db.commit()
    return {"id": existing.id, "title": existing.title, "version": existing.version}


@router.post("/retrieve")
def hybrid_rag_retrieve(
    payload: KnowledgeSearchIn,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    all_docs = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.org_id == current_user.org_id)
        .all()
    )
    docs = [d for d in all_docs if _is_authorized(d, current_user)]
    denied_count = len(all_docs) - len(docs)
    if not docs:
        return {
            "query": payload.query,
            "answer": "No authorized knowledge documents match this query.",
            "results": [],
            "denied_filtered": denied_count,
        }

    corpus = [f"{d.title} {d.content}" for d in docs]
    q_terms = {t for t in re.findall(r"[a-z0-9]{2,}", payload.query.lower())}
    vec = TfidfVectorizer(stop_words="english")
    try:
        mat = vec.fit_transform(corpus + [payload.query])
        sims = (mat[:-1] @ mat[-1].T).toarray().ravel()
    except ValueError:
        sims = np.zeros(len(docs))

    ranked = []
    for doc, sim in zip(docs, sims):
        hay_terms = set(re.findall(r"[a-z0-9]{2,}", f"{doc.title} {doc.content}".lower()))
        kw_score = (len(q_terms & hay_terms) / len(q_terms)) if q_terms else 0.0
        hybrid = float(0.65 * sim + 0.35 * kw_score)
        if hybrid > 0:
            ranked.append((hybrid, doc))

    ranked.sort(key=lambda x: x[0], reverse=True)
    top = ranked[: payload.top_k]
    results = [
        {
            "document_id": d.id,
            "title": d.title,
            "version": d.version,
            "source_ref": d.source_ref,
            "score": round(score, 4),
            "excerpt": d.content[:280].replace("\n", " "),
        }
        for score, d in top
    ]
    synthesized = (
        f"Retrieved {len(results)} authorized source(s) for '{payload.query}': "
        + " | ".join(f"[{r['title']} v{r['version']}] {r['excerpt'][:120]}" for r in results[:2])
        if results
        else "No sufficiently relevant authorized sources found."
    )
    return {
        "query": payload.query,
        "answer": synthesized,
        "results": results,
        "denied_filtered": denied_count,
        "retrieval_mode": "local_hybrid_tfidf_keyword",
    }


@router.get("/graph")
def get_knowledge_graph(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    allowed_docs = {
        d.id: d
        for d in db.query(KnowledgeDocument).filter(KnowledgeDocument.org_id == current_user.org_id).all()
        if _is_authorized(d, current_user)
    }
    if not allowed_docs:
        return {"node_count": 0, "edge_count": 0, "nodes": [], "edges": []}

    entities = (
        db.query(KnowledgeEntity)
        .filter(
            KnowledgeEntity.org_id == current_user.org_id,
            KnowledgeEntity.document_id.in_(list(allowed_docs.keys())),
        )
        .all()
    )
    g = nx.Graph()
    for ent in entities:
        g.add_node(ent.entity_name, type=ent.entity_type, document_id=ent.document_id)
        if ent.related_to:
            g.add_node(ent.related_to, type="concept")
            g.add_edge(ent.entity_name, ent.related_to, relation=ent.relation_type, confidence=ent.confidence)

    centrality = nx.degree_centrality(g) if g.number_of_nodes() > 0 else {}
    nodes = [
        {"id": n, "type": g.nodes[n].get("type", "concept"), "centrality": round(centrality.get(n, 0.0), 3)}
        for n in g.nodes()
    ]
    edges = [
        {"source": u, "target": v, "relation": data.get("relation", "related"), "confidence": data.get("confidence", 0.75)}
        for u, v, data in g.edges(data=True)
    ]
    return {"node_count": len(nodes), "edge_count": len(edges), "nodes": nodes, "edges": edges}

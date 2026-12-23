"""Autonomous AI Research Agents API (v7.0).

Multi-step research planning, dataset exploration, grounded evidence collection
with explicit source attribution (never invents citations), human approval
checkpoints for consequential actions, execution history, and failure recovery.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import Dataset, KnowledgeDocument, ResearchAgentRun, User
from app.services.ai_engine import extract_business_insights, generate_executive_summary
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/research-agents", tags=["AI Research Agents"])

_CONSEQUENTIAL_KEYWORDS = ("publish", "delete", "broadcast", "external share", "send email", "overwrite")


class ResearchPlanIn(BaseModel):
    topic: str = Field(min_length=4, max_length=240)
    dataset_id: Optional[int] = None
    include_knowledge_base: bool = True
    max_steps: int = Field(default=4, ge=2, le=8)


class ApprovalIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    notes: str = ""


def _build_research_plan(topic: str, has_dataset: bool, use_kb: bool, max_steps: int) -> List[dict]:
    steps = [
        {"step": 1, "action": "scope_question", "detail": f"Decompose research objective for: {topic}"},
    ]
    if has_dataset:
        steps.append({"step": 2, "action": "explore_dataset", "detail": "Profile numeric KPIs, variance, and anomalies on authorized dataset"})
    if use_kb:
        steps.append({"step": len(steps) + 1, "action": "retrieve_knowledge", "detail": "Search authorized Knowledge Hub documents for grounded citations"})
    steps.append({"step": len(steps) + 1, "action": "synthesize_report", "detail": "Compile evidence-backed executive summary with strict source attribution"})
    return steps[:max_steps]


@router.get("/runs")
def list_research_runs(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ResearchAgentRun)
        .filter(ResearchAgentRun.org_id == current_user.org_id)
        .order_by(ResearchAgentRun.id.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": r.id,
            "topic": r.topic,
            "dataset_id": r.dataset_id,
            "status": r.status,
            "requires_approval": r.requires_approval,
            "approved_by": r.approved_by,
            "checkpoint_step": r.checkpoint_step,
            "evidence_count": len(r.evidence_json or []),
            "citation_count": len(r.citations_json or []),
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/runs/{run_id}")
def get_research_run(
    run_id: int,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    run = (
        db.query(ResearchAgentRun)
        .filter(ResearchAgentRun.id == run_id, ResearchAgentRun.org_id == current_user.org_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Research run not found.")
    return {
        "id": run.id,
        "topic": run.topic,
        "dataset_id": run.dataset_id,
        "status": run.status,
        "requires_approval": run.requires_approval,
        "approved_by": run.approved_by,
        "checkpoint_step": run.checkpoint_step,
        "plan": run.plan_json,
        "evidence": run.evidence_json,
        "citations": run.citations_json,
        "report_summary": run.report_summary,
        "error_message": run.error_message,
        "created_at": run.created_at,
    }


@router.post("/runs", status_code=status.HTTP_201_CREATED)
def run_research_agent(
    payload: ResearchPlanIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    ds = None
    if payload.dataset_id is not None:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Authorized dataset not found.")

    plan = _build_research_plan(payload.topic, ds is not None, payload.include_knowledge_base, payload.max_steps)
    needs_approval = any(k in payload.topic.lower() for k in _CONSEQUENTIAL_KEYWORDS)

    if needs_approval:
        run = ResearchAgentRun(
            org_id=current_user.org_id,
            user_id=current_user.id,
            dataset_id=ds.id if ds else None,
            topic=payload.topic,
            status="awaiting_approval",
            requires_approval=True,
            plan_json=plan,
            evidence_json=[],
            citations_json=[],
            report_summary="Paused at human approval checkpoint because topic requests a consequential action.",
            checkpoint_step=1,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        record_audit(db, current_user, "research.paused_for_approval", "research_agent_run", run.id, {"topic": payload.topic})
        return get_research_run(run.id, current_user, db)

    evidence, citations, summary_parts = _collect_grounded_evidence(db, current_user, ds, payload.topic, payload.include_knowledge_base)
    run = ResearchAgentRun(
        org_id=current_user.org_id,
        user_id=current_user.id,
        dataset_id=ds.id if ds else None,
        topic=payload.topic,
        status="completed",
        requires_approval=False,
        plan_json=plan,
        evidence_json=evidence,
        citations_json=citations,
        report_summary=" ".join(summary_parts) if summary_parts else "No authorized dataset or matching knowledge documents were found for this topic; no evidence was fabricated.",
        checkpoint_step=len(plan),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    record_audit(db, current_user, "research.completed", "research_agent_run", run.id, {"citations": len(citations)})
    return get_research_run(run.id, current_user, db)


def _collect_grounded_evidence(
    db: Session,
    current_user: User,
    ds: Optional[Dataset],
    topic: str,
    use_kb: bool,
) -> tuple[list, list, list]:
    evidence: list = []
    citations: list = []
    summary_parts: list = []

    if ds is not None:
        records = load_dataset_records(db, ds)
        if records:
            summ = generate_executive_summary(ds.name, records)
            ins = extract_business_insights(records)
            summary_parts.append(summ["summary"])
            evidence.append({
                "source_type": "dataset",
                "source_id": ds.id,
                "source_name": ds.name,
                "row_count": len(records),
                "findings": summ.get("key_findings", [])[:5],
                "top_insights": [i["title"] for i in ins[:3]],
            })
            citations.append({
                "ref_id": f"ds-{ds.id}",
                "type": "dataset",
                "title": ds.name,
                "detail": f"{len(records)} authorized rows analyzed",
            })

    if use_kb:
        terms = {t for t in topic.lower().split() if len(t) >= 3}
        docs = db.query(KnowledgeDocument).filter(KnowledgeDocument.org_id == current_user.org_id).all()
        for doc in docs:
            if not _can_read_doc(doc, current_user):
                continue
            hay = f"{doc.title} {doc.content}".lower()
            hits = sum(1 for t in terms if t in hay)
            if hits > 0:
                excerpt = doc.content[:220].replace("\n", " ")
                evidence.append({
                    "source_type": "knowledge_document",
                    "source_id": doc.id,
                    "source_name": doc.title,
                    "matched_terms": hits,
                    "excerpt": excerpt,
                })
                citations.append({
                    "ref_id": f"doc-{doc.id}-v{doc.version}",
                    "type": "knowledge_document",
                    "title": doc.title,
                    "detail": f"v{doc.version} ({doc.source_ref})",
                })
        if any(e["source_type"] == "knowledge_document" for e in evidence):
            doc_cnt = sum(1 for e in evidence if e["source_type"] == "knowledge_document")
            summary_parts.append(f"Grounded with {doc_cnt} authorized knowledge document citation(s).")

    return evidence, citations, summary_parts


def _can_read_doc(doc: KnowledgeDocument, user: User) -> bool:
    if doc.org_id != user.org_id:
        return False
    if user.role in ("super_admin", "org_admin"):
        return True
    if doc.visibility == "org":
        return True
    if doc.visibility == "private":
        return doc.owner_user_id == user.id
    allowed = doc.allowed_roles_json or []
    return user.role in allowed or doc.owner_user_id == user.id


@router.post("/runs/{run_id}/approve")
def approve_research_run(
    run_id: int,
    payload: ApprovalIn,
    current_user: User = Depends(require_permission("reports:approve")),
    db: Session = Depends(get_db),
):
    run = (
        db.query(ResearchAgentRun)
        .filter(ResearchAgentRun.id == run_id, ResearchAgentRun.org_id == current_user.org_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Research run not found.")
    if run.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail="Run is not awaiting approval.")

    if payload.decision == "reject":
        run.status = "failed"
        run.approved_by = current_user.email
        run.error_message = f"Rejected by {current_user.email}: {payload.notes or 'No reason supplied.'}"
        db.commit()
        return get_research_run(run.id, current_user, db)

    ds = db.get(Dataset, run.dataset_id) if run.dataset_id else None
    if ds and ds.org_id != current_user.org_id:
        ds = None
    evidence, citations, summary_parts = _collect_grounded_evidence(db, current_user, ds, run.topic, True)
    run.status = "completed"
    run.approved_by = current_user.email
    run.evidence_json = evidence
    run.citations_json = citations
    run.report_summary = ("Approved and completed. " + " ".join(summary_parts)).strip()
    run.checkpoint_step = len(run.plan_json or [])
    db.commit()
    record_audit(db, current_user, "research.approved", "research_agent_run", run.id, {"approved_by": current_user.email})
    return get_research_run(run.id, current_user, db)


@router.post("/runs/{run_id}/recover")
def recover_research_run(
    run_id: int,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    run = (
        db.query(ResearchAgentRun)
        .filter(ResearchAgentRun.id == run_id, ResearchAgentRun.org_id == current_user.org_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Research run not found.")
    ds = db.get(Dataset, run.dataset_id) if run.dataset_id else None
    if ds and ds.org_id != current_user.org_id:
        ds = None
    evidence, citations, summary_parts = _collect_grounded_evidence(db, current_user, ds, run.topic, True)
    run.status = "recovered"
    run.evidence_json = evidence
    run.citations_json = citations
    run.report_summary = ("Recovered from checkpoint. " + " ".join(summary_parts)).strip()
    run.error_message = ""
    run.checkpoint_step = len(run.plan_json or [])
    db.commit()
    return get_research_run(run.id, current_user, db)

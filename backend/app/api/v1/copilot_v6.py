"""Advanced AI Business Copilot API (v6.0): multi-turn conversational analytics reusing v4/v5 engines."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import CopilotConversation, CopilotMessage, Dataset, SemanticMetric, User
from app.services.ai_engine import extract_business_insights, generate_executive_summary
from app.services.ai_v2_engine import answer_dataset_question
from app.services.ingestion_engine import load_dataset_records

router = APIRouter(prefix="/copilot", tags=["AI Business Copilot"])


class ConversationIn(BaseModel):
    title: str = Field(min_length=2, max_length=220)
    dataset_id: int


class AskIn(BaseModel):
    message: str = Field(min_length=2, max_length=1200)


@router.get("/conversations")
def list_conversations(current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    rows = db.query(CopilotConversation).filter(CopilotConversation.org_id == current_user.org_id).order_by(CopilotConversation.updated_at.desc()).all()
    return [{"id": c.id, "title": c.title, "dataset_id": c.dataset_id, "created_at": c.created_at} for c in rows]


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(payload: ConversationIn, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    conv = CopilotConversation(org_id=current_user.org_id, user_id=current_user.id, dataset_id=ds.id, title=payload.title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"id": conv.id, "title": conv.title, "dataset_id": ds.id}


@router.get("/conversations/{conv_id}/messages")
def get_messages(conv_id: int, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    conv = db.query(CopilotConversation).filter(CopilotConversation.id == conv_id, CopilotConversation.org_id == current_user.org_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = db.query(CopilotMessage).filter(CopilotMessage.conversation_id == conv.id).order_by(CopilotMessage.id.asc()).all()
    return [{"id": m.id, "role": m.role, "content": m.content, "metadata": m.metadata_json, "created_at": m.created_at} for m in msgs]


@router.post("/conversations/{conv_id}/ask")
def ask_copilot(conv_id: int, payload: AskIn, current_user: User = Depends(require_permission("analytics:read")), db: Session = Depends(get_db)):
    conv = db.query(CopilotConversation).filter(CopilotConversation.id == conv_id, CopilotConversation.org_id == current_user.org_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    ds = db.get(Dataset, conv.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Linked dataset missing.")
    records = load_dataset_records(db, ds)
    db.add(CopilotMessage(conversation_id=conv.id, role="user", content=payload.message))

    low = payload.message.lower()
    requires_approval = any(k in low for k in ["delete", "publish", "send email", "broadcast", "overwrite"])
    if requires_approval:
        reply = "This action is consequential and requires explicit human approval before execution. Please submit it through Governance Approvals or AI Agent Studio."
        meta = {"intent": "approval_required", "requires_approval": True}
    elif "summary" in low or "summarize" in low:
        summ = generate_executive_summary(ds.name, records)
        reply = summ["summary"]
        meta = {"intent": "summary", "findings_count": len(summ["key_findings"])}
    elif "insight" in low or "risk" in low:
        ins = extract_business_insights(records)
        reply = " | ".join(f"{i['title']}: {i['explanation']}" for i in ins[:3]) or "No significant swings detected."
        meta = {"intent": "insights", "count": len(ins)}
    elif "metric" in low or "kpi" in low:
        metrics = db.query(SemanticMetric).filter(SemanticMetric.org_id == current_user.org_id, SemanticMetric.dataset_id == ds.id).all()
        reply = (
            "Defined semantic KPIs: " + ", ".join(f"{m.display_name} ({m.expression}, v{m.version})" for m in metrics)
            if metrics else "No semantic metrics defined for this dataset yet. Visit Semantic Metrics to certify reusable KPIs."
        )
        meta = {"intent": "semantic_lookup", "metrics_count": len(metrics)}
    else:
        qa = answer_dataset_question(ds.name, records, payload.message)
        reply = qa["answer"]
        meta = {"intent": "dataset_qa", "evidence": qa["evidence"]}

    assistant_msg = CopilotMessage(conversation_id=conv.id, role="assistant", content=reply, metadata_json=meta)
    db.add(assistant_msg)
    db.commit()
    return {"conversation_id": conv.id, "reply": reply, "metadata": meta}

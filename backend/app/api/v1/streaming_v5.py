"""Real-Time Streaming Analytics API (v5.0): local event bus, windowed KPIs, backpressure, DLQ & replay."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import StreamChannel, StreamDeadLetter, StreamEvent, User

router = APIRouter(prefix="/streaming", tags=["Real-Time Streaming Analytics"])


class ChannelIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    metric_key: str = "amount"
    window_seconds: int = Field(default=60, ge=5, le=86400)
    max_buffer_events: int = Field(default=1000, ge=10, le=100000)
    retention_hours: int = Field(default=24, ge=1, le=720)


class IngestEventIn(BaseModel):
    payload: Dict[str, Any]
    event_key: str = ""


@router.get("/channels")
def list_channels(current_user: User = Depends(require_permission("ingestion:read")), db: Session = Depends(get_db)):
    rows = db.query(StreamChannel).filter(StreamChannel.org_id == current_user.org_id).order_by(StreamChannel.created_at.desc()).all()
    out = []
    for c in rows:
        cnt = db.query(StreamEvent).filter(StreamEvent.channel_id == c.id).count()
        dlq_cnt = db.query(StreamDeadLetter).filter(StreamDeadLetter.channel_id == c.id, StreamDeadLetter.replayed == False).count()
        out.append({
            "id": c.id, "name": c.name, "metric_key": c.metric_key, "window_seconds": c.window_seconds,
            "max_buffer_events": c.max_buffer_events, "event_count": cnt, "dead_letters": dlq_cnt, "is_active": c.is_active,
        })
    return out


@router.post("/channels", status_code=status.HTTP_201_CREATED)
def create_channel(payload: ChannelIn, current_user: User = Depends(require_permission("ingestion:run")), db: Session = Depends(get_db)):
    c = StreamChannel(org_id=current_user.org_id, **payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name}


@router.post("/channels/{channel_id}/events")
def ingest_event(channel_id: int, body: IngestEventIn, current_user: User = Depends(require_permission("ingestion:run")), db: Session = Depends(get_db)):
    c = db.query(StreamChannel).filter(StreamChannel.id == channel_id, StreamChannel.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Stream channel not found.")

    # Backpressure check
    cur_count = db.query(StreamEvent).filter(StreamEvent.channel_id == c.id).count()
    if cur_count >= c.max_buffer_events:
        db.add(StreamDeadLetter(org_id=current_user.org_id, channel_id=c.id, raw_payload_json=body.payload, reason="Backpressure buffer full"))
        db.commit()
        raise HTTPException(status_code=429, detail="Channel buffer full; event routed to dead-letter queue.")

    raw_val = body.payload.get(c.metric_key)
    try:
        metric_val = float(raw_val)
    except (TypeError, ValueError):
        dlq = StreamDeadLetter(org_id=current_user.org_id, channel_id=c.id, raw_payload_json=body.payload, reason=f"Missing or non-numeric metric '{c.metric_key}'")
        db.add(dlq)
        db.commit()
        return {"accepted": False, "routed_to_dlq": True, "dlq_id": dlq.id, "reason": dlq.reason}

    evt = StreamEvent(org_id=current_user.org_id, channel_id=c.id, event_key=body.event_key, metric_value=metric_val, payload_json=body.payload)
    db.add(evt)
    db.commit()
    return {"accepted": True, "event_id": evt.id, "metric_value": metric_val}


@router.get("/channels/{channel_id}/window")
def windowed_stats(channel_id: int, current_user: User = Depends(require_permission("ingestion:read")), db: Session = Depends(get_db)):
    c = db.query(StreamChannel).filter(StreamChannel.id == channel_id, StreamChannel.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Stream channel not found.")
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=c.window_seconds)
    rows = db.query(StreamEvent).filter(StreamEvent.channel_id == c.id).order_by(StreamEvent.created_at.desc()).limit(500).all()
    in_window = [r.metric_value for r in rows if (r.created_at if r.created_at.tzinfo else r.created_at.replace(tzinfo=timezone.utc)) >= cutoff]
    if not in_window:
        return {"channel": c.name, "window_seconds": c.window_seconds, "count": 0, "sum": 0.0, "avg": 0.0, "min": 0.0, "max": 0.0}
    return {
        "channel": c.name, "window_seconds": c.window_seconds, "count": len(in_window),
        "sum": round(sum(in_window), 2), "avg": round(sum(in_window) / len(in_window), 2),
        "min": round(min(in_window), 2), "max": round(max(in_window), 2),
    }


@router.post("/channels/{channel_id}/replay-dlq")
def replay_dlq(channel_id: int, current_user: User = Depends(require_permission("ingestion:run")), db: Session = Depends(get_db)):
    c = db.query(StreamChannel).filter(StreamChannel.id == channel_id, StreamChannel.org_id == current_user.org_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Stream channel not found.")
    dlqs = db.query(StreamDeadLetter).filter(StreamDeadLetter.channel_id == c.id, StreamDeadLetter.replayed == False).all()
    replayed = 0
    for d in dlqs:
        try:
            mv = float(d.raw_payload_json.get(c.metric_key))
            db.add(StreamEvent(org_id=current_user.org_id, channel_id=c.id, metric_value=mv, payload_json=d.raw_payload_json))
            d.replayed = True
            replayed += 1
        except (TypeError, ValueError):
            continue
    db.commit()
    return {"checked": len(dlqs), "replayed": replayed}

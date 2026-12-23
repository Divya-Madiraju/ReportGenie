"""Business Process Mining API (v8.0).

Deterministic event-log ingestion, process discovery, case/activity/transition
analysis, variant comparison, bottleneck & rework detection, cycle-time metrics,
and conformance checking against an explicitly defined process model.
Clearly distinguishes observed event data from inferred process patterns.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import ProcessEventLog, ProcessModelDefinition, User

router = APIRouter(prefix="/process-mining", tags=["Process Mining"])


class EventItemIn(BaseModel):
    case_id: str = Field(min_length=1, max_length=120)
    activity: str = Field(min_length=1, max_length=160)
    event_ts: datetime
    resource: str = ""


class IngestEventsIn(BaseModel):
    process_name: str = Field(min_length=2, max_length=160)
    events: List[EventItemIn] = Field(min_length=1, max_length=2000)


class ProcessModelIn(BaseModel):
    process_name: str = Field(min_length=2, max_length=160)
    expected_sequence: List[str] = Field(min_length=1)
    allowed_transitions: List[List[str]] = []


@router.get("/processes")
def list_processes(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    rows = db.query(ProcessEventLog.process_name).filter(ProcessEventLog.org_id == current_user.org_id).distinct().all()
    return [r[0] for r in rows]


@router.post("/events", status_code=status.HTTP_201_CREATED)
def ingest_process_events(
    payload: IngestEventsIn,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    for ev in payload.events:
        db.add(ProcessEventLog(
            org_id=current_user.org_id,
            process_name=payload.process_name,
            case_id=ev.case_id,
            activity=ev.activity,
            event_ts=ev.event_ts,
            resource=ev.resource,
        ))
    db.commit()
    return {"process_name": payload.process_name, "ingested_events": len(payload.events)}


@router.post("/models", status_code=status.HTTP_201_CREATED)
def define_process_model(
    payload: ProcessModelIn,
    current_user: User = Depends(require_permission("analytics:run")),
    db: Session = Depends(get_db),
):
    allowed = payload.allowed_transitions or [
        [payload.expected_sequence[i], payload.expected_sequence[i + 1]]
        for i in range(len(payload.expected_sequence) - 1)
    ]
    rec = (
        db.query(ProcessModelDefinition)
        .filter(ProcessModelDefinition.org_id == current_user.org_id, ProcessModelDefinition.process_name == payload.process_name)
        .first()
    )
    if rec:
        rec.expected_sequence_json = payload.expected_sequence
        rec.allowed_transitions_json = allowed
        rec.owner_email = current_user.email
    else:
        rec = ProcessModelDefinition(
            org_id=current_user.org_id,
            process_name=payload.process_name,
            expected_sequence_json=payload.expected_sequence,
            allowed_transitions_json=allowed,
            owner_email=current_user.email,
        )
        db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "process_name": rec.process_name,
        "expected_sequence": rec.expected_sequence_json,
        "allowed_transitions": rec.allowed_transitions_json,
    }


@router.get("/discover/{process_name}")
def discover_process(
    process_name: str,
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    events = (
        db.query(ProcessEventLog)
        .filter(ProcessEventLog.org_id == current_user.org_id, ProcessEventLog.process_name == process_name)
        .order_by(ProcessEventLog.case_id.asc(), ProcessEventLog.event_ts.asc())
        .all()
    )
    if not events:
        raise HTTPException(status_code=404, detail="No events found for this process.")

    cases = defaultdict(list)
    activity_counts = Counter()
    for ev in events:
        cases[ev.case_id].append(ev)
        activity_counts[ev.activity] += 1

    transitions = Counter()
    trans_durations = defaultdict(list)
    variants = Counter()
    cycle_times_min = []
    rework_cases = 0

    for cid, ev_list in cases.items():
        seq = [e.activity for e in ev_list]
        variants[" → ".join(seq)] += 1
        if len(seq) != len(set(seq)):
            rework_cases += 1
        t0, t1 = ev_list[0].event_ts, ev_list[-1].event_ts
        cycle_times_min.append(max(0.0, (t1 - t0).total_seconds() / 60.0))
        for i in range(len(ev_list) - 1):
            a, b = ev_list[i], ev_list[i + 1]
            key = f"{a.activity} → {b.activity}"
            transitions[key] += 1
            trans_durations[key].append(max(0.0, (b.event_ts - a.event_ts).total_seconds() / 60.0))

    bottlenecks = [
        {
            "transition": k,
            "count": transitions[k],
            "avg_wait_minutes": round(sum(v) / len(v), 2),
            "max_wait_minutes": round(max(v), 2),
        }
        for k, v in trans_durations.items()
    ]
    bottlenecks.sort(key=lambda x: x["avg_wait_minutes"], reverse=True)

    # Optional conformance checking if explicit model exists
    model = (
        db.query(ProcessModelDefinition)
        .filter(ProcessModelDefinition.org_id == current_user.org_id, ProcessModelDefinition.process_name == process_name)
        .first()
    )
    conformance = None
    if model:
        allowed_set = {tuple(pair) for pair in (model.allowed_transitions_json or [])}
        conformant = 0
        deviations = Counter()
        for cid, ev_list in cases.items():
            ok = True
            for i in range(len(ev_list) - 1):
                pair = (ev_list[i].activity, ev_list[i + 1].activity)
                if allowed_set and pair not in allowed_set:
                    ok = False
                    deviations[f"{pair[0]} → {pair[1]}"] += 1
            if ok:
                conformant += 1
        conformance = {
            "expected_sequence": model.expected_sequence_json,
            "conformant_cases": conformant,
            "total_cases": len(cases),
            "conformance_rate_pct": round((conformant / max(1, len(cases))) * 100.0, 2),
            "unexpected_transitions": [{"transition": k, "count": v} for k, v in deviations.most_common(10)],
        }

    return {
        "process_name": process_name,
        "observed_event_summary": {
            "event_count": len(events),
            "case_count": len(cases),
            "activities": dict(activity_counts),
            "avg_cycle_time_minutes": round(sum(cycle_times_min) / max(1, len(cycle_times_min)), 2),
            "rework_case_count": rework_cases,
            "rework_rate_pct": round((rework_cases / max(1, len(cases))) * 100.0, 2),
        },
        "inferred_process_patterns": {
            "note": "Transitions and bottlenecks are deterministically inferred from observed timestamps; validate root causes operationally.",
            "top_variants": [{"path": k, "cases": v} for k, v in variants.most_common(8)],
            "bottlenecks": bottlenecks[:10],
        },
        "conformance": conformance,
    }

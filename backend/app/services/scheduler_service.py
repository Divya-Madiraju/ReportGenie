"""Timezone-aware report scheduling and multi-channel distribution service."""

from __future__ import annotations

import smtplib
import time
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

import requests
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    Dataset,
    GeneratedReport,
    Notification,
    ReportDefinition,
    ReportExecutionLog,
    ReportSchedule,
)
from app.services.exporters.exporter import export_report
from app.services.ingestion_engine import load_dataset_records
from app.services.report_engine import execute_report_config


def compute_next_run(frequency: str, tz_name: str = "UTC", base: datetime | None = None) -> datetime:
    try:
        tz = ZoneInfo(tz_name or "UTC")
    except Exception:
        tz = timezone.utc
    now_local = (base or datetime.now(timezone.utc)).astimezone(tz)
    freq = frequency.lower()
    if freq == "hourly":
        nxt = now_local + timedelta(hours=1)
    elif freq == "weekly":
        nxt = now_local + timedelta(days=7)
    elif freq == "monthly":
        nxt = now_local + timedelta(days=30)
    elif freq == "quarterly":
        nxt = now_local + timedelta(days=90)
    else:
        nxt = now_local + timedelta(days=1)
    return nxt.astimezone(timezone.utc)


def run_schedule_now(db: Session, schedule: ReportSchedule, triggered_by_user_id: int | None = None) -> Dict[str, Any]:
    report = db.get(ReportDefinition, schedule.report_id)
    if not report:
        raise ValueError("Linked report definition not found.")
    ds = db.get(Dataset, report.dataset_id)
    if not ds:
        raise ValueError("Linked dataset not found.")

    t0 = time.perf_counter()
    records = load_dataset_records(db, ds)
    cond = schedule.condition_json or {}
    if cond.get("min_rows") and len(records) < int(cond["min_rows"]):
        schedule.last_status = "skipped_condition"
        schedule.last_run_at = datetime.now(timezone.utc)
        schedule.next_run_at = compute_next_run(schedule.frequency, schedule.timezone)
        db.commit()
        return {"status": "skipped_condition", "reason": f"Row count {len(records)} below threshold {cond['min_rows']}"}

    result = execute_report_config(records, report.config_json)
    summary = f"Scheduled {schedule.frequency} delivery of '{report.name}' ({result['total_rows']} rows)."
    generated_files: List[Dict[str, Any]] = []

    for fmt in (schedule.output_formats_json or ["pdf"]):
        ext = "xlsx" if fmt.lower() in {"xlsx", "excel"} else fmt.lower()
        out_path = settings.storage_path / "exports" / f"sched_{schedule.id}_{uuid.uuid4().hex[:8]}.{ext}"
        export_report(report.name, report.description, result["columns"], result["rows"], result["kpis"], summary, ext, out_path)
        gen = GeneratedReport(
            org_id=schedule.org_id,
            report_id=report.id,
            report_version=report.current_version,
            output_format=ext,
            period_label=schedule.frequency,
            file_path=str(out_path),
            file_size_bytes=out_path.stat().st_size,
            row_count=result["total_rows"],
            status="completed",
            summary_text=summary,
            generated_by=triggered_by_user_id,
        )
        db.add(gen)
        db.flush()
        generated_files.append({"id": gen.id, "format": ext, "path": str(out_path)})

    delivery_notes: List[str] = []
    channels = schedule.channels_json or ["in_app"]
    if "in_app" in channels:
        db.add(Notification(
            org_id=schedule.org_id,
            user_id=triggered_by_user_id or schedule.created_by,
            title=f"Report Ready: {report.name}",
            message=f"{summary} Formats: {', '.join(g['format'].upper() for g in generated_files)}",
            severity="info",
            category="report_delivery",
            link="/reports",
        ))
        delivery_notes.append("in_app:delivered")

    if "email" in channels and schedule.recipients:
        if settings.SMTP_HOST:
            try:
                _send_smtp(schedule, report.name, summary)
                delivery_notes.append(f"email:sent({len(schedule.recipients)})")
            except Exception as exc:
                delivery_notes.append(f"email:failed({exc})")
        else:
            delivery_notes.append(f"email:queued_no_smtp({len(schedule.recipients)})")

    if "webhook" in channels and schedule.webhook_url:
        try:
            requests.post(
                schedule.webhook_url,
                json={"event": "report.generated", "report_id": report.id, "report_name": report.name, "rows": result["total_rows"]},
                timeout=8,
            )
            delivery_notes.append("webhook:delivered")
        except Exception as exc:
            delivery_notes.append(f"webhook:failed({exc})")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    db.add(ReportExecutionLog(org_id=schedule.org_id, report_id=report.id, schedule_id=schedule.id, status="completed", output_format=",".join(g["format"] for g in generated_files), duration_ms=duration_ms))
    schedule.last_status = "completed"
    schedule.last_run_at = datetime.now(timezone.utc)
    schedule.next_run_at = compute_next_run(schedule.frequency, schedule.timezone)
    db.commit()
    return {"status": "completed", "duration_ms": duration_ms, "exports": generated_files, "delivery": delivery_notes}


def _send_smtp(schedule: ReportSchedule, report_name: str, summary: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = f"[ReportGenie] {report_name}"
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = ", ".join(r.email for r in schedule.recipients)
    msg.set_content(summary)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        smtp.send_message(msg)

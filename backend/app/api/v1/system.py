"""System health, diagnostics, and platform metadata endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter
from sqlalchemy import text

from app.connectors.registry import registry
from app.core.config import settings
from app.db.session import engine

router = APIRouter(prefix="/system", tags=["System"])


@router.get("/health")
def health_check():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_connected": db_ok,
        "supported_connectors": len(registry.list_catalog()),
        "supported_export_formats": ["pdf", "xlsx", "csv", "html", "json", "docx"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

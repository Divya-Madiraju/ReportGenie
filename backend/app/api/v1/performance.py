"""Performance engine API: cache telemetry, chunked streaming stats, and benchmark runner."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import PerformanceBenchmark, User
from app.services.performance_engine import query_cache, run_benchmark

router = APIRouter(prefix="/performance", tags=["Performance & Benchmarking"])


@router.get("/cache")
def cache_stats(current_user: User = Depends(require_permission("org:read"))):
    return query_cache.stats()


@router.post("/benchmark")
def execute_benchmark(rows: int = 25000, current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    res = run_benchmark(rows)
    row = PerformanceBenchmark(
        org_id=current_user.org_id,
        benchmark_name=res["benchmark_name"],
        rows_processed=res["rows_processed"],
        duration_ms=res["duration_ms"],
        rows_per_second=res["rows_per_second"],
        cache_hit_rate_pct=res["cache_hit_rate_pct"],
        details_json=res,
    )
    db.add(row)
    db.commit()
    return res


@router.get("/benchmarks")
def list_benchmarks(current_user: User = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    rows = db.query(PerformanceBenchmark).filter(PerformanceBenchmark.org_id == current_user.org_id).order_by(PerformanceBenchmark.created_at.desc()).limit(25).all()
    return [
        {"id": b.id, "benchmark_name": b.benchmark_name, "rows_processed": b.rows_processed, "duration_ms": b.duration_ms, "rows_per_second": b.rows_per_second, "cache_hit_rate_pct": b.cache_hit_rate_pct, "created_at": b.created_at}
        for b in rows
    ]

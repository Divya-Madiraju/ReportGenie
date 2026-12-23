"""In-process API latency, request volume, and error-rate telemetry middleware."""

from __future__ import annotations

import time
from collections import Counter, deque
from threading import Lock
from typing import Deque, Dict, Tuple

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


class MetricsCollector:
    def __init__(self, max_samples: int = 1000) -> None:
        self._lock = Lock()
        self._latencies: Deque[float] = deque(maxlen=max_samples)
        self._status_counts: Counter = Counter()
        self._path_counts: Counter = Counter()
        self._errors: Deque[Dict] = deque(maxlen=50)
        self.started_at = time.time()

    def record(self, method: str, path: str, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self._latencies.append(latency_ms)
            self._status_counts[str(status_code // 100) + "xx"] += 1
            self._path_counts[f"{method} {path}"] += 1
            if status_code >= 500:
                self._errors.append({"method": method, "path": path, "status": status_code, "latency_ms": round(latency_ms, 2)})

    def snapshot(self) -> Dict:
        with self._lock:
            lats = sorted(self._latencies)
            n = len(lats)
            def pct(p: float) -> float:
                if not n:
                    return 0.0
                return round(lats[min(n - 1, int(n * p))], 2)
            total = sum(self._status_counts.values())
            err_5xx = self._status_counts.get("5xx", 0)
            return {
                "uptime_seconds": round(time.time() - self.started_at, 1),
                "total_requests": total,
                "error_rate_pct": round((err_5xx / total * 100.0) if total else 0.0, 2),
                "latency_ms": {"p50": pct(0.5), "p95": pct(0.95), "p99": pct(0.99), "avg": round(sum(lats) / n, 2) if n else 0.0},
                "status_breakdown": dict(self._status_counts),
                "top_endpoints": [{"endpoint": k, "hits": v} for k, v in self._path_counts.most_common(10)],
                "recent_errors": list(self._errors),
            }


metrics_collector = MetricsCollector()


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        metrics_collector.record(request.method, request.url.path, response.status_code, elapsed_ms)
        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response

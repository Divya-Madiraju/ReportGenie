"""Connector SDK v3.0 Toolkit: auth adapters, pagination helpers, token-bucket rate limiter, retry, and certification."""

from __future__ import annotations

import base64
import time
from typing import Any, Callable, Dict, Iterator, List

from app.connectors.registry import registry


class TokenBucketRateLimiter:
    def __init__(self, rate_per_second: float = 10.0, capacity: float = 20.0) -> None:
        self.rate = rate_per_second
        self.capacity = capacity
        self.tokens = capacity
        self.last_refill = time.monotonic()

    def consume(self, tokens: float = 1.0) -> bool:
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_refill = now
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False


def build_auth_headers(auth_type: str, creds: Dict[str, str]) -> Dict[str, str]:
    t = auth_type.lower()
    if t == "bearer" and creds.get("token"):
        return {"Authorization": f"Bearer {creds['token']}"}
    if t == "api_key" and creds.get("api_key"):
        hdr = creds.get("header_name", "X-API-Key")
        return {hdr: creds["api_key"]}
    if t == "basic" and creds.get("username"):
        raw = f"{creds['username']}:{creds.get('password', '')}".encode("utf-8")
        return {"Authorization": f"Basic {base64.b64encode(raw).decode('ascii')}"}
    return {}


def paginate_records(fetch_page: Callable[[int, int], List[Dict[str, Any]]], page_size: int = 100, max_pages: int = 50) -> Iterator[Dict[str, Any]]:
    for page in range(1, max_pages + 1):
        rows = fetch_page(page, page_size)
        if not rows:
            break
        yield from rows
        if len(rows) < page_size:
            break


def retry_with_backoff(fn: Callable[[], Any], max_attempts: int = 3, base_delay: float = 0.05) -> Any:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if attempt < max_attempts - 1:
                time.sleep(base_delay * (2 ** attempt))
    raise last_exc or RuntimeError("Retry failed.")


def certify_connector(source_type: str) -> Dict[str, Any]:
    """Run automated SDK compliance checks against a registered connector class."""
    cls = registry.get(source_type)
    meta = cls.metadata()
    checks = [
        {"check": "has_source_type", "passed": bool(meta.get("source_type"))},
        {"check": "has_display_name", "passed": bool(meta.get("display_name"))},
        {"check": "has_category", "passed": bool(meta.get("category"))},
        {"check": "has_description", "passed": len(meta.get("description", "")) >= 10},
        {"check": "implements_test_connection", "passed": callable(getattr(cls, "test_connection", None))},
        {"check": "implements_fetch_records", "passed": callable(getattr(cls, "fetch_records", None))},
        {"check": "implements_infer_schema", "passed": callable(getattr(cls, "infer_schema", None))},
    ]
    passed_cnt = sum(1 for c in checks if c["passed"])
    return {
        "source_type": source_type,
        "passed": passed_cnt == len(checks),
        "checks_passed": passed_cnt,
        "checks_total": len(checks),
        "checks": checks,
    }

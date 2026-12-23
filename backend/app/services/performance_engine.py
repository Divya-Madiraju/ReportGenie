"""Large Dataset Performance Engine: LRU TTL cache, chunked streaming aggregation, and micro-benchmarking."""

from __future__ import annotations

import time
from collections import OrderedDict
from threading import Lock
from typing import Any, Dict, Iterable, List

import numpy as np
import pandas as pd


class TTLCache:
    def __init__(self, max_items: int = 128, ttl_seconds: int = 120) -> None:
        self.max_items = max_items
        self.ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Any | None:
        with self._lock:
            item = self._store.get(key)
            if not item:
                self.misses += 1
                return None
            exp, val = item
            if exp < time.monotonic():
                self._store.pop(key, None)
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return val

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._store[key] = (time.monotonic() + self.ttl_seconds, value)
            self._store.move_to_end(key)
            while len(self._store) > self.max_items:
                self._store.popitem(last=False)

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {
            "entries": len(self._store),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": round((self.hits / total * 100.0) if total else 0.0, 2),
        }


query_cache = TTLCache()


def streaming_aggregate(chunks: Iterable[List[Dict[str, Any]]], group_col: str, metric_col: str) -> Dict[str, float]:
    """Memory-efficient incremental chunked aggregation across arbitrarily large streams."""
    totals: Dict[str, float] = {}
    for chunk in chunks:
        for row in chunk:
            key = str(row.get(group_col, "unknown"))
            try:
                val = float(row.get(metric_col, 0) or 0)
            except (ValueError, TypeError):
                val = 0.0
            totals[key] = totals.get(key, 0.0) + val
    return {k: round(v, 2) for k, v in sorted(totals.items(), key=lambda x: x[1], reverse=True)}


def run_benchmark(num_rows: int = 25000) -> Dict[str, Any]:
    """Run reproducible vectorized Pandas/NumPy aggregation benchmark."""
    n = max(1000, min(num_rows, 200000))
    rng = np.random.default_rng(42)
    t0 = time.perf_counter()
    df = pd.DataFrame({
        "department": rng.choice(["Sales", "Engineering", "Finance", "Ops", "Support", "Marketing"], size=n),
        "revenue": rng.uniform(500, 50000, size=n),
        "cost": rng.uniform(200, 35000, size=n),
    })
    df["profit"] = df["revenue"] - df["cost"]
    grouped = df.groupby("department", as_index=False)[["revenue", "cost", "profit"]].sum()
    elapsed_ms = max(0.1, (time.perf_counter() - t0) * 1000.0)
    rps = round((n / elapsed_ms) * 1000.0, 1)
    return {
        "benchmark_name": "vectorized_groupby_aggregation",
        "rows_processed": n,
        "duration_ms": round(elapsed_ms, 2),
        "rows_per_second": rps,
        "cache_hit_rate_pct": query_cache.stats()["hit_rate_pct"],
        "groups_computed": len(grouped),
    }

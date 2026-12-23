"""Comprehensive ReportGenie v3.0 Enterprise test suite.

Covers AST formula sandbox + financial/date functions + circular dependency detection,
cross-dataset visual joins + query planning, priority job queue + dependencies + workers,
BFS lineage impact analysis + snapshots, tenant quotas/plans, TTL cache + streaming +
vectorized benchmarks, Connector SDK certification + pagination + rate-limiter, and
SHA-256 verified backups + collaborative report edit locks.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v3_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v3_storage")

from app.connectors.sdk_kit import TokenBucketRateLimiter, build_auth_headers, certify_connector, paginate_records  # noqa: E402
from app.main import app  # noqa: E402
from app.services.formula_engine import detect_circular_dependencies, evaluate_expression, parse_and_validate  # noqa: E402
from app.services.join_engine import execute_visual_join  # noqa: E402
from app.services.lineage_engine import trace_lineage  # noqa: E402
from app.services.performance_engine import TTLCache, run_benchmark, streaming_aggregate  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _hdr(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@reportgenie.local", "password": "Admin@ReportGenie2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_formula_ast_sandbox_and_cycles():
    ctx = {"revenue": 1000, "expense": 600, "start_d": "2026-01-01", "end_d": "2026-01-31"}
    assert evaluate_expression("MARGIN(revenue, expense)", ctx) == 40.0
    assert evaluate_expression("IF(revenue > 500, ROUND(revenue * 0.1, 2), 0)", ctx) == 100.0
    assert evaluate_expression("DAYS_BETWEEN(start_d, end_d)", ctx) == 30
    assert evaluate_expression("CAGR(100, 144, 2)", ctx) == 20.0
    assert evaluate_expression("NPV(0.1, 110, 121)", ctx) == 200.0

    # Sandbox must reject unsafe syntax
    bad = parse_and_validate("__import__('os').system('echo hi')")
    assert bad["valid"] is False

    cycles = detect_circular_dependencies({"A": ["B"], "B": ["C"], "C": ["A"], "D": ["revenue"]})
    assert {"A", "B", "C"}.issubset(set(cycles))
    assert "D" not in cycles


def test_visual_join_engine():
    left = [{"dept": "Sales", "rev": 100}, {"dept": "Ops", "rev": 50}]
    right = [{"dept": "Sales", "owner": "Alice"}, {"dept": "RD", "owner": "Bob"}]
    res_l = execute_visual_join("L", left, [{"right_name": "R", "right_records": right, "join_type": "left", "left_key": "dept", "right_key": "dept"}])
    assert res_l["total_rows"] == 2
    res_f = execute_visual_join("L", left, [{"right_name": "R", "right_records": right, "join_type": "full", "left_key": "dept", "right_key": "dept"}])
    assert res_f["total_rows"] == 3
    assert len(res_f["plan"]) == 2


def test_lineage_bfs_and_sdk_kit():
    edges = [
        {"upstream": "ds:erp", "downstream": "table:sales"},
        {"upstream": "table:sales", "downstream": "rep:exec"},
        {"upstream": "table:sales", "downstream": "rep:board"},
    ]
    tr = trace_lineage(edges, "table:sales")
    assert tr["upstream"] == ["ds:erp"]
    assert set(tr["downstream"]) == {"rep:exec", "rep:board"}
    assert tr["blast_radius_score"] == 40

    rl = TokenBucketRateLimiter(rate_per_second=100, capacity=2)
    assert rl.consume() is True
    assert rl.consume() is True
    assert rl.consume() is False
    assert "Authorization" in build_auth_headers("bearer", {"token": "abc"})
    paged = list(paginate_records(lambda p, s: [{"i": p}] if p <= 2 else [], page_size=1, max_pages=5))
    assert len(paged) == 2
    assert certify_connector("csv")["passed"] is True


def test_performance_cache_streaming_and_benchmark():
    c = TTLCache(max_items=2, ttl_seconds=60)
    c.set("k1", 10)
    assert c.get("k1") == 10
    assert c.get("missing") is None
    assert c.stats()["hits"] == 1

    agg = streaming_aggregate([[{"g": "A", "v": 10}, {"g": "B", "v": 5}], [{"g": "A", "v": 15}]], "g", "v")
    assert agg == {"A": 25.0, "B": 5.0}

    bench = run_benchmark(5000)
    assert bench["rows_processed"] == 5000
    assert bench["rows_per_second"] > 0


def test_v3_end_to_end_apis(client: TestClient):
    h = _hdr(client)

    # Formula API + cycle prevention
    fv = client.post("/api/v1/formulas/evaluate", headers=h, json={"expression": "MARGIN(1000, 750)"})
    assert fv.status_code == 200 and fv.json()["value"] == 25.0

    # Job queue + dependencies + worker dispatch
    j1 = client.post("/api/v1/jobs", headers=h, json={"name": "Parent Load", "priority": 1})
    j2 = client.post("/api/v1/jobs", headers=h, json={"name": "Child Report", "priority": 2, "depends_on_job_id": j1.json()["id"]})
    assert j1.status_code == 201 and j2.status_code == 201
    disp = client.post("/api/v1/jobs/dispatch", headers=h)
    assert disp.status_code == 200 and j1.json()["id"] in disp.json()["dispatched"]

    # Lineage snapshot
    snap = client.post("/api/v1/lineage-v3/snapshots", headers=h, json={"label": "v3-baseline"})
    assert snap.status_code == 201

    # Tenants & plans
    tu = client.get("/api/v1/tenants/current/usage", headers=h)
    assert tu.status_code == 200 and tu.json()["quotas"]["max_users"] >= 1

    # Performance benchmark API
    pb = client.post("/api/v1/performance/benchmark?rows=5000", headers=h)
    assert pb.status_code == 200 and pb.json()["rows_processed"] == 5000

    # Connector certification
    cert = client.post("/api/v1/connector-sdk/certify-all", headers=h)
    assert cert.status_code == 200 and cert.json()["all_passed"] is True

    # Backup + collaborative lock
    bk = client.post("/api/v1/ops-v3/backups", headers=h, json={"backup_name": "pytest_bk"})
    assert bk.status_code == 201 and len(bk.json()["checksum_sha256"]) == 64

    rep_id = client.get("/api/v1/reports", headers=h).json()[0]["id"]
    lk = client.post("/api/v1/ops-v3/locks/acquire", headers=h, json={"report_id": rep_id, "base_version": 1})
    assert lk.status_code == 200 and lk.json()["locked"] is True
    rel = client.post(f"/api/v1/ops-v3/locks/{rep_id}/release", headers=h)
    assert rel.status_code == 200

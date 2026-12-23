"""Comprehensive ReportGenie v2.0 Enterprise test suite.

Covers Data Warehouse (star/snowflake, SCD Type 2, marts), DAG pipeline orchestration
(cycle detection, parallel layer execution), Data Catalog & lineage, Advanced Analytics
(correlation, regression, decomposition, variance, sensitivity, RCA, benchmarks),
Collaboration, RLS & column masking, AI v2 narratives/compare/Q&A, Marketplace,
17 industry packs, and Monitoring telemetry.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v2_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v2_storage")

from app.main import app  # noqa: E402
from app.services.advanced_analytics import (  # noqa: E402
    compute_correlation_matrix,
    compute_kpi_benchmark,
    compute_root_cause_attribution,
    compute_trend_decomposition,
    compute_variance_analysis,
    run_regression_analysis,
    run_scenario_sensitivity,
)
from app.services.industry_service import INDUSTRY_PACKS, generate_synthetic_dataset  # noqa: E402
from app.services.pipeline_dag import build_execution_layers  # noqa: E402
from app.services.security_policy import apply_rls_and_masking, mask_value  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _hdr(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@reportgenie.local", "password": "Admin@ReportGenie2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_warehouse_star_scd2_and_mart(client: TestClient):
    h = _hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    ds_id = next(d for d in datasets if d["category"] == "financial")["id"]

    wh = client.post("/api/v1/warehouse/schemas", headers=h, json={"name": "Finance Star DW", "schema_type": "star"})
    assert wh.status_code == 201
    wh_id = wh.json()["id"]

    dim = client.post(f"/api/v1/warehouse/schemas/{wh_id}/dimensions", headers=h, json={
        "name": "dim_department", "source_dataset_id": ds_id, "natural_key": "department", "attributes": ["department"], "scd_type": 2
    })
    assert dim.status_code == 201
    load_d = client.post(f"/api/v1/warehouse/dimensions/{dim.json()['id']}/load", headers=h)
    assert load_d.status_code == 200
    assert load_d.json()["current_rows"] >= 1

    fact = client.post(f"/api/v1/warehouse/schemas/{wh_id}/facts", headers=h, json={
        "name": "fact_financials", "source_dataset_id": ds_id, "measures": ["revenue", "profit"], "dimension_keys": ["department", "period"]
    })
    assert fact.status_code == 201
    load_f = client.post(f"/api/v1/warehouse/facts/{fact.json()['id']}/load?mode=full", headers=h)
    assert load_f.status_code == 200
    assert len(load_f.json()["index_hints"]) >= 2

    mart = client.post("/api/v1/warehouse/marts", headers=h, json={
        "warehouse_id": wh_id, "name": "Dept Revenue Mart", "domain": "finance",
        "query_spec": {"dataset_id": ds_id, "group_by": ["department"], "metrics": {"revenue": "sum"}}
    })
    assert mart.status_code == 201
    mat = client.post(f"/api/v1/warehouse/marts/{mart.json()['id']}/materialize", headers=h)
    assert mat.status_code == 200
    assert mat.json()["row_count"] >= 1


def test_dag_cycle_detection_and_execution(client: TestClient):
    layers = build_execution_layers(["a", "b", "c", "d"], [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")])
    assert layers == [["a"], ["b", "c"], ["d"]]
    with pytest.raises(ValueError):
        build_execution_layers(["x", "y"], [("x", "y"), ("y", "x")])

    h = _hdr(client)
    ds_id = client.get("/api/v1/datasets", headers=h).json()[0]["id"]
    dag = client.post("/api/v1/pipelines/dags", headers=h, json={
        "name": "Finance ETL DAG",
        "nodes": [
            {"node_key": "src", "label": "Ingest Ledger", "node_type": "source", "config": {"dataset_id": ds_id}},
            {"node_key": "clean", "label": "Dedup", "node_type": "transform", "config": {"steps": [{"operation": "drop_duplicates", "config": {}}]}},
            {"node_key": "qc", "label": "Quality Gate", "node_type": "quality", "config": {"min_score": 50}},
            {"node_key": "rep", "label": "Publish Mart", "node_type": "report", "config": {}},
        ],
        "edges": [
            {"source_key": "src", "target_key": "clean"},
            {"source_key": "clean", "target_key": "qc"},
            {"source_key": "qc", "target_key": "rep"},
        ],
    })
    assert dag.status_code == 201
    run = client.post(f"/api/v1/pipelines/dags/{dag.json()['id']}/run", headers=h)
    assert run.status_code == 200
    assert run.json()["status"] == "completed"
    assert len(run.json()["node_results"]) == 4


def test_catalog_lineage_and_glossary(client: TestClient):
    h = _hdr(client)
    ds_id = client.get("/api/v1/datasets", headers=h).json()[0]["id"]
    up = client.post("/api/v1/catalog/entries", headers=h, json={
        "dataset_id": ds_id, "business_name": "FY26 Certified Ledger", "domain": "finance", "classification": "confidential", "certified": True
    })
    assert up.status_code == 200
    hits = client.get("/api/v1/catalog/search?q=Certified", headers=h).json()
    assert len(hits) >= 1

    term = client.post("/api/v1/catalog/glossary", headers=h, json={"term": "EBITDA", "definition": "Earnings before interest, taxes, depreciation, and amortization."})
    assert term.status_code == 201
    lin = client.get("/api/v1/catalog/lineage", headers=h).json()
    assert len(lin["derived_edges"]) >= 1


def test_advanced_analytics_suite():
    fin = generate_synthetic_dataset("financial", seed=42)
    corr = compute_correlation_matrix(fin)
    assert "revenue" in corr["columns"]
    reg = run_regression_analysis(fin, "profit", ["revenue", "expense"])
    assert reg["r2_score"] > 0.9
    dec = compute_trend_decomposition(fin[:16], "revenue", window=4)
    assert len(dec["series"]) == 16
    var = compute_variance_analysis(fin, "revenue", "budget", "department")
    assert len(var["breakdown"]) >= 1
    scen = run_scenario_sensitivity(fin, "revenue")
    assert len(scen["scenarios"]) == 7
    rca = compute_root_cause_attribution(fin, "revenue", "department")
    assert len(rca["drivers"]) >= 1
    bm = compute_kpi_benchmark(fin, "revenue", 300000)
    assert bm["status"] in {"on_track", "near_target", "at_risk"}


def test_collaboration_security_ai_v2_marketplace_monitoring(client: TestClient):
    h = _hdr(client)
    rep_id = client.get("/api/v1/reports", headers=h).json()[0]["id"]
    datasets = client.get("/api/v1/datasets", headers=h).json()
    ds_id = datasets[0]["id"]

    # Collaboration
    c = client.post("/api/v1/collaboration/comments", headers=h, json={"report_id": rep_id, "body": "Q4 variance looks solid."})
    assert c.status_code == 201
    sh = client.post("/api/v1/collaboration/shares", headers=h, json={"report_id": rep_id, "expires_hours": 24})
    assert sh.status_code == 201
    sub = client.post("/api/v1/collaboration/subscriptions", headers=h, json={"report_id": rep_id, "frequency": "weekly"})
    assert sub.status_code == 201

    # RLS & Column Masking unit + API
    rows = [{"dept": "Finance", "email": "alice@corp.com", "salary": 120000}, {"dept": "Ops", "email": "bob@corp.com", "salary": 95000}]
    secured = apply_rls_and_masking(rows, "viewer", [{"role_name": "viewer", "column_name": "dept", "operator": "eq", "filter_value": "Finance"}], [{"role_name": "viewer", "column_name": "email", "access_mode": "mask", "mask_strategy": "email"}])
    assert len(secured) == 1
    assert "***@" in secured[0]["email"]
    assert mask_value("secret", "redact") == "[REDACTED]"

    # AI v2 Narratives, Compare, Charts, Q&A
    nar = client.post("/api/v1/ai-v2/narrative", headers=h, json={"dataset_id": ds_id, "audience": "executive"})
    assert nar.status_code == 200
    assert len(nar.json()["narrative"]) > 40
    cmp_r = client.post("/api/v1/ai-v2/compare", headers=h, json={"dataset_a_id": ds_id, "dataset_b_id": datasets[1]["id"]})
    assert cmp_r.status_code == 200
    qa = client.post("/api/v1/ai-v2/qa", headers=h, json={"dataset_id": ds_id, "question": "What is the average revenue?"})
    assert qa.status_code == 200
    assert "average" in qa.json()["answer"].lower()

    # Marketplace
    mkt = client.get("/api/v1/marketplace/connectors", headers=h).json()
    assert len(mkt) >= 12

    # 17 Industry packs
    assert len(INDUSTRY_PACKS) == 17
    for ind in ("banking", "insurance", "logistics", "manufacturing", "telecom", "real_estate", "hospitality", "ecommerce", "government", "nonprofit"):
        assert len(generate_synthetic_dataset(ind)) >= 20

    # Monitoring
    mon = client.get("/api/v1/monitoring/overview", headers=h)
    assert mon.status_code == 200
    assert mon.json()["api"]["total_requests"] >= 1
    assert "memory_rss_mb" in mon.json()["system"]

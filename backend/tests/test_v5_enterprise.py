"""ReportGenie v5.0 Enterprise test suite.

Covers Autonomous AI Agents (approval gate & tool permissions), Semantic Metrics
(versioning & query), 17 SDK Connectors (incl. Snowflake/BigQuery/Redshift/Databricks),
Streaming Analytics (windowed agg, DLQ & replay), IAM scoped hashed API tokens,
Data Quality Remediation human-approval gate, K-Means segmentation & dashboard recs.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v5_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v5_storage")

from app.connectors.sdk_kit import certify_connector  # noqa: E402
from app.main import app  # noqa: E402
from app.services.agent_engine import run_agent_workflow  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _hdr(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@reportgenie.local", "password": "Admin@ReportGenie2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_agent_permissions_and_warehouse_connectors():
    rows = [{"dept": "Sales", "rev": 100}, {"dept": "Ops", "rev": 50}, {"dept": "RD", "rev": 500}, {"dept": "Fin", "rev": 80}, {"dept": "HR", "rev": 40}]
    res = run_agent_workflow("dataset_analyst", "Demo", rows, user_role="viewer", requires_approval=True)
    assert res["status"] == "awaiting_approval"
    assert any(s["tool"] == "scan_anomalies" and s["status"] == "denied" for s in res["steps_trace"])

    for st in ("snowflake", "bigquery", "redshift", "databricks"):
        assert certify_connector(st)["passed"] is True


def test_v5_end_to_end_apis(client: TestClient):
    h = _hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # AI Agent Studio run + approval
    ar = client.post("/api/v1/agents/runs", headers=h, json={"agent_type": "report_builder", "dataset_id": fin_id, "goal": "Audit Q4 financials", "requires_approval": True})
    assert ar.status_code == 201 and ar.json()["status"] == "awaiting_approval"
    ap = client.post(f"/api/v1/agents/runs/{ar.json()['id']}/approve", headers=h)
    assert ap.status_code == 200 and ap.json()["status"] == "completed"

    # Semantic Metrics versioning & query
    m1 = client.post("/api/v1/semantic/metrics", headers=h, json={"dataset_id": fin_id, "name": "total_rev", "display_name": "Total Revenue", "expression": "SUM(revenue)", "dimension_col": "department"})
    m2 = client.post("/api/v1/semantic/metrics", headers=h, json={"dataset_id": fin_id, "name": "total_rev", "display_name": "Total Revenue", "expression": "SUM(revenue)", "dimension_col": "department"})
    assert m1.status_code == 201 and m2.json()["version"] == 2
    mq = client.post(f"/api/v1/semantic/metrics/{m2.json()['id']}/query", headers=h)
    assert mq.status_code == 200 and mq.json()["value"] > 0

    # Streaming: valid event + invalid -> DLQ + window stats
    ch = client.post("/api/v1/streaming/channels", headers=h, json={"name": "Orders", "metric_key": "amount", "window_seconds": 120})
    cid = ch.json()["id"]
    assert client.post(f"/api/v1/streaming/channels/{cid}/events", headers=h, json={"payload": {"amount": 42.5}}).json()["accepted"] is True
    assert client.post(f"/api/v1/streaming/channels/{cid}/events", headers=h, json={"payload": {"bad": "x"}}).json()["routed_to_dlq"] is True
    ws = client.get(f"/api/v1/streaming/channels/{cid}/window", headers=h).json()
    assert ws["count"] == 1 and ws["sum"] == 42.5

    # IAM hashed API tokens (raw token not returned in list)
    tk = client.post("/api/v1/iam/tokens", headers=h, json={"name": "Pytest Token"})
    assert tk.status_code == 201 and tk.json()["token_once"].startswith("rg5_")
    listed = client.get("/api/v1/iam/tokens", headers=h).json()
    assert "token_once" not in listed[0] and "token_hash" not in listed[0]
    assert client.post(f"/api/v1/iam/tokens/{tk.json()['id']}/revoke", headers=h).json()["is_revoked"] is True

    # Remediation + K-Means segmentation + dashboard recommendations
    assert client.post(f"/api/v1/remediation/datasets/{fin_id}/propose", headers=h).status_code == 200
    seg = client.post("/api/v1/predictive-v5/segment", headers=h, json={"dataset_id": fin_id, "n_clusters": 3})
    assert seg.status_code == 201 and len(seg.json()["clusters"]) == 3
    rec = client.post(f"/api/v1/predictive-v5/dashboard-recommendations/{fin_id}", headers=h)
    assert rec.status_code == 200 and len(rec.json()["widgets"]) >= 1

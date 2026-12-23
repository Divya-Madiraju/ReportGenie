"""ReportGenie v6.0 Enterprise test suite.

Covers Lakehouse medallion promotion (bronze->silver->gold), AI Business Copilot
multi-turn & approval guardrails, Financial Intelligence, NetworkX Graph Analytics,
Federated Analytics tenant isolation, MLOps registry/promotion/rollback, Incident
management lifecycle, Document classification/table extraction, and Command Center.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v6_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v6_storage")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _hdr(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@reportgenie.local", "password": "Admin@ReportGenie2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_v6_lakehouse_copilot_financial_graph(client: TestClient):
    h = _hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # Lakehouse Bronze -> Silver -> Gold
    b = client.post("/api/v1/lakehouse/bronze", headers=h, json={"dataset_id": fin_id, "name": "raw_fin"})
    assert b.status_code == 201
    s = client.post(f"/api/v1/lakehouse/tables/{b.json()['id']}/promote", headers=h, json={"target_layer": "silver"})
    assert s.status_code == 201 and s.json()["layer"] == "silver"
    g = client.post(f"/api/v1/lakehouse/tables/{s.json()['id']}/promote", headers=h, json={"target_layer": "gold"})
    assert g.status_code == 201 and g.json()["layer"] == "gold"

    # AI Copilot + human-approval guard
    conv = client.post("/api/v1/copilot/conversations", headers=h, json={"title": "Q4 Review", "dataset_id": fin_id})
    assert conv.status_code == 201
    cid = conv.json()["id"]
    a1 = client.post(f"/api/v1/copilot/conversations/{cid}/ask", headers=h, json={"message": "Summarize this dataset"})
    assert a1.status_code == 200 and a1.json()["metadata"]["intent"] == "summary"
    a2 = client.post(f"/api/v1/copilot/conversations/{cid}/ask", headers=h, json={"message": "Delete old records"})
    assert a2.status_code == 200 and a2.json()["metadata"]["requires_approval"] is True

    # Financial Intelligence
    fin = client.post("/api/v1/financial/analyze", headers=h, json={"dataset_id": fin_id})
    assert fin.status_code == 200 and fin.json()["total_revenue"] > 0

    # Graph Analytics (NetworkX)
    gr = client.get("/api/v1/graph/analyze", headers=h)
    assert gr.status_code == 200 and gr.json()["node_count"] >= 2


def test_v6_federated_mlops_incidents_docs_command(client: TestClient):
    h = _hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # Federated query must deny non-existent / unauthorized dataset IDs cleanly
    fed = client.post("/api/v1/federated/aggregate", headers=h, json={"dataset_ids": [fin_id, 999999], "metric_col": "revenue", "agg": "sum"})
    assert fed.status_code == 200
    assert fed.json()["authorized_sources"] == 1 and fed.json()["denied_sources"] == 1

    # MLOps lifecycle: register -> experiment -> promote -> rollback
    m = client.post("/api/v1/mlops/models", headers=h, json={"name": "RevForecast", "algorithm": "HoltWinters", "metrics": {"rmse": 1200}})
    assert m.status_code == 201
    mid = m.json()["id"]
    exp = client.post(f"/api/v1/mlops/models/{mid}/experiments", headers=h, json={"metrics": {"rmse": 950}})
    assert exp.status_code == 201 and exp.json()["version"] == 2
    assert client.post(f"/api/v1/mlops/models/{mid}/promote?stage=production", headers=h).json()["stage"] == "production"
    assert client.post(f"/api/v1/mlops/models/{mid}/rollback", headers=h).json()["active_version"] == 1

    # Incidents: create -> ack -> escalate -> resolve
    inc = client.post("/api/v1/incidents", headers=h, json={"title": "Pipeline Delay", "severity": "high"})
    iid = inc.json()["id"]
    assert client.post(f"/api/v1/incidents/{iid}/acknowledge", headers=h).json()["status"] == "acknowledged"
    assert client.post(f"/api/v1/incidents/{iid}/escalate", headers=h).json()["escalation_level"] == 1
    assert client.post(f"/api/v1/incidents/{iid}/resolve", headers=h, json={"resolution_note": "Cleared"}).json()["status"] == "resolved"

    # Document Intelligence
    doc = client.post("/api/v1/documents", headers=h, json={"title": "Q4 Earnings", "raw_text": "Revenue rose 14%. Profit exceeded targets.\ndept,rev\nSales,100\nOps,80"})
    assert doc.status_code == 201
    assert doc.json()["doc_type"] == "financial" and doc.json()["tables_found"] == 1

    # Unified Command Center
    cc = client.get("/api/v1/command-center/overview", headers=h)
    assert cc.status_code == 200
    assert cc.json()["data_platform"]["lakehouse_tables"] >= 3

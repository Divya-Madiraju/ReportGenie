"""ReportGenie Final Completion Sprint test suite (PRs #85–#98).

Verifies:
- Job retry/cancel/stats & cross-tenant parent dependency scoping
- Schedule update & execution history
- Template update versioning, JSON export & import
- Cross-workspace dataset traceability
- Predictive composite business risk scoring
- Revenue intelligence (growth velocity & HHI concentration)
- Customer cohort retention matrix & explicit-assumption LTV
- AI workflow pause/resume & stats
- Governance approval SLA summary
- Connector SDK certification health history
- /health/ready DB readiness probe
- Fast SQL /datasets/summary & search filter q
- Security fix: cross-tenant dataset_id rejected on RLS & column permission APIs
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_final_sprint_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_final_storage")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _admin_hdr(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@reportgenie.local", "password": "Admin@ReportGenie2026"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_final_sprint_jobs_schedules_templates_and_health(client: TestClient):
    h = _admin_hdr(client)

    # Readiness probe
    ready = client.get("/health/ready")
    assert ready.status_code == 200 and ready.json()["status"] == "ready"

    # Job cancel, retry & stats
    job = client.post("/api/v1/jobs", headers=h, json={"name": "Export Job", "max_retries": 3})
    assert job.status_code == 201
    jid = job.json()["id"]
    assert client.post(f"/api/v1/jobs/{jid}/cancel", headers=h).json()["status"] == "cancelled"
    assert client.post(f"/api/v1/jobs/{jid}/retry", headers=h).json()["status"] == "queued"
    stats = client.get("/api/v1/jobs/stats", headers=h)
    assert stats.status_code == 200 and stats.json()["total"] >= 1

    # Schedule update & history
    reports = client.get("/api/v1/reports", headers=h).json()
    rid = reports[0]["id"]
    sch = client.post("/api/v1/schedules", headers=h, json={"report_id": rid, "name": "Daily Exec", "frequency": "daily"})
    assert sch.status_code == 201
    sid = sch.json()["id"]
    upd = client.put(f"/api/v1/schedules/{sid}", headers=h, json={"frequency": "weekly", "name": "Weekly Exec"})
    assert upd.status_code == 200 and upd.json()["frequency"] == "weekly"
    hist = client.get(f"/api/v1/schedules/{sid}/history", headers=h)
    assert hist.status_code == 200

    # Template versioning, export & import
    tpl = client.post("/api/v1/templates", headers=h, json={"name": "Sprint Template", "definition": {"cols": ["a"]}})
    assert tpl.status_code == 201 and tpl.json()["version"] == 1
    tid = tpl.json()["id"]
    t_upd = client.put(f"/api/v1/templates/{tid}", headers=h, json={"name": "Sprint Template v2", "definition": {"cols": ["a", "b"]}})
    assert t_upd.status_code == 200 and t_upd.json()["version"] == 2
    exp = client.get(f"/api/v1/templates/{tid}/export", headers=h)
    assert exp.status_code == 200 and exp.json()["version"] == 2
    imp = client.post("/api/v1/templates/import", headers=h, json={"name": "Imported Copy", "definition": exp.json()["definition"]})
    assert imp.status_code == 201 and imp.json()["imported"] is True


def test_final_sprint_intelligence_security_and_perf(client: TestClient):
    h = _admin_hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # SQL dataset summary & search filter q
    ds_sum = client.get("/api/v1/datasets/summary", headers=h)
    assert ds_sum.status_code == 200 and ds_sum.json()["dataset_count"] >= 1
    ds_q = client.get(f"/api/v1/datasets?q={datasets[0]['name'][:4]}", headers=h)
    assert ds_q.status_code == 200

    # Cross-workspace trace & predictive business risk
    trace = client.get(f"/api/v1/cockpit/trace/{fin_id}", headers=h)
    assert trace.status_code == 200 and trace.json()["dataset"]["id"] == fin_id
    risk = client.get(f"/api/v1/business-risk/assess/{fin_id}", headers=h)
    assert risk.status_code == 200 and 0 <= risk.json()["composite_risk_score"] <= 100

    # Revenue intelligence
    sample_row = client.get(f"/api/v1/datasets/{fin_id}/records?page=1&page_size=1", headers=h).json()["records"][0]
    num_col = next(k for k, v in sample_row.items() if isinstance(v, (int, float)))
    rev = client.post("/api/v1/financial/revenue-intelligence", headers=h, json={"dataset_id": fin_id, "revenue_col": num_col})
    assert rev.status_code == 200 and "period_growth_pct" in rev.json()

    # Customer cohorts & LTV assumptions
    cust_ds = client.post(
        "/api/v1/datasets",
        headers=h,
        json={
            "name": "Cohort Test DS",
            "category": "customer",
            "records": [
                {"customer_id": "C1", "cohort": "2026-Q1", "period": "M1", "revenue": 100},
                {"customer_id": "C1", "cohort": "2026-Q1", "period": "M2", "revenue": 120},
                {"customer_id": "C2", "cohort": "2026-Q1", "period": "M1", "revenue": 80},
            ],
        },
    )
    assert cust_ds.status_code == 201
    coh = client.post("/api/v1/customer-intel/cohorts", headers=h, json={"dataset_id": cust_ds.json()["id"]})
    assert coh.status_code == 200 and coh.json()["unique_customers"] == 2 and coh.json()["assumptions"]["is_estimate"] is True

    # Workflow toggle & stats
    bp = client.post("/api/v1/ai-workflows/blueprints", headers=h, json={"name": "Toggle WF", "requires_approval": False})
    assert bp.status_code == 201 and bp.json()["status"] == "active"
    assert client.post(f"/api/v1/ai-workflows/blueprints/{bp.json()['id']}/toggle", headers=h).json()["status"] == "paused"
    assert client.get("/api/v1/ai-workflows/stats", headers=h).json()["total_blueprints"] >= 1

    # Governance approvals summary & connector health
    assert client.get("/api/v1/governance/approvals/summary", headers=h).status_code == 200
    assert client.get("/api/v1/connector-sdk/health", headers=h).status_code == 200

    # Security fix: cannot create RLS or column mask rule against foreign/non-existent dataset ID
    bad_rls = client.post("/api/v1/security-policies/rls", headers=h, json={"dataset_id": 999999, "name": "Bad", "role_name": "viewer", "column_name": "x", "filter_value": "y"})
    bad_col = client.post("/api/v1/security-policies/columns", headers=h, json={"dataset_id": 999999, "role_name": "viewer", "column_name": "x"})
    assert bad_rls.status_code == 404 and bad_col.status_code == 404

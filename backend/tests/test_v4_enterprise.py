"""ReportGenie v4.0 Enterprise test suite.

Covers AI Report Studio (fallback, versioning, regeneration, exports), NL-to-SQL
security guardrails & read-only execution, dashboard versioning/snapshots, live
collaborative presence, anomaly alert threshold evaluation, MSSQL connector SDK
certification, compliance audit search/export, and cross-tenant isolation.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v4_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v4_storage")

from app.connectors.sdk_kit import certify_connector  # noqa: E402
from app.core.exceptions import SafeQueryViolationError  # noqa: E402
from app.main import app  # noqa: E402
from app.services.nl_sql_engine import execute_readonly_on_records, validate_readonly_sql  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _hdr(client: TestClient, email: str = "admin@reportgenie.local", password: str = "Admin@ReportGenie2026") -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_nl_sql_security_guardrails():
    allowed = {"sales"}
    safe = validate_readonly_sql("SELECT dept, SUM(rev) FROM sales GROUP BY dept", allowed, max_rows=50)
    assert "LIMIT 50" in safe

    # Row cap clamping
    capped = validate_readonly_sql("SELECT * FROM sales LIMIT 99999", allowed, max_rows=25)
    assert "LIMIT 25" in capped

    for malicious in (
        "DROP TABLE sales",
        "DELETE FROM sales WHERE 1=1",
        "SELECT * FROM sales; DROP TABLE sales",
        "SELECT * FROM sales -- comment",
        "SELECT * FROM other_tenant_table",
        "PRAGMA table_info(sales)",
        "ATTACH DATABASE 'evil.db' AS e",
    ):
        with pytest.raises(SafeQueryViolationError):
            validate_readonly_sql(malicious, allowed)

    rows = [{"dept": "Sales", "rev": 100}, {"dept": "Sales", "rev": 200}, {"dept": "Ops", "rev": 50}]
    res = execute_readonly_on_records("sales", rows, "SELECT dept, SUM(rev) AS total FROM sales GROUP BY dept ORDER BY total DESC")
    assert res["row_count"] == 2
    assert res["rows"][0]["total"] == 300


def test_ai_report_studio_fallback_and_export(client: TestClient):
    h = _hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # External provider without key must transparently fall back to local engine
    draft = client.post("/api/v1/ai-studio/drafts", headers=h, json={
        "dataset_id": fin_id,
        "title": "Q4 Board Report",
        "prompt": "Summarize revenue growth and risk factors.",
        "provider": "openai",
    })
    assert draft.status_code == 201
    body = draft.json()
    assert body["fallback_used"] is True
    assert body["provider"] == "local_deterministic"
    assert len(body["sections"]) == 4

    regen = client.post(f"/api/v1/ai-studio/drafts/{body['id']}/regenerate", headers=h, json={"prompt": "Highlight departmental profit variance."})
    assert regen.status_code == 200
    assert regen.json()["version"] == 2

    exp = client.post(f"/api/v1/ai-studio/drafts/{body['id']}/export?output_format=pdf", headers=h)
    assert exp.status_code == 200
    assert exp.content.startswith(b"%PDF")


def test_nl_sql_api_and_blocking(client: TestClient):
    h = _hdr(client)
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    ok = client.post("/api/v1/nl-sql/query", headers=h, json={"dataset_id": fin_id, "question": "Show top 3 revenue by department"})
    assert ok.status_code == 200
    assert ok.json()["row_count"] <= 3

    blocked = client.post("/api/v1/nl-sql/query", headers=h, json={"dataset_id": fin_id, "question": "bad", "custom_sql": "DROP TABLE users"})
    assert blocked.status_code == 403

    hist = client.get("/api/v1/nl-sql/history", headers=h).json()
    assert any(r["status"] == "blocked" for r in hist)


def test_dashboards_presence_alerts_compliance_and_mssql(client: TestClient):
    h = _hdr(client)
    dash_id = client.get("/api/v1/dashboards", headers=h).json()[0]["id"]
    ver = client.post(f"/api/v1/dashboards-v4/{dash_id}/versions", headers=h, json={"label": "v4 baseline"})
    assert ver.status_code == 201
    snap = client.post(f"/api/v1/dashboards-v4/{dash_id}/snapshots", headers=h, json={"name": "Exec Snap"})
    assert snap.status_code == 201 and len(snap.json()["checksum_sha256"]) == 64

    # Presence
    hb = client.post("/api/v1/presence/heartbeat", headers=h, json={"resource_type": "dashboard", "resource_id": str(dash_id), "active_section": "kpis"})
    assert hb.status_code == 200
    act = client.get(f"/api/v1/presence/active?resource_type=dashboard&resource_id={dash_id}", headers=h).json()
    assert len(act["active_users"]) >= 1

    # Anomaly alerts
    datasets = client.get("/api/v1/datasets", headers=h).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]
    rule = client.post("/api/v1/alerts-v4/rules", headers=h, json={"dataset_id": fin_id, "name": "Rev Spike", "metric_column": "revenue", "method": "zscore", "threshold_score": 0.5})
    assert rule.status_code == 201
    ev = client.post(f"/api/v1/alerts-v4/rules/{rule.json()['id']}/evaluate", headers=h)
    assert ev.status_code == 200

    # MSSQL connector certified
    assert certify_connector("mssql")["passed"] is True

    # Compliance audit search + CSV export
    summ = client.get("/api/v1/compliance/summary", headers=h).json()
    assert summ["total_audit_events"] >= 1
    csv_exp = client.post("/api/v1/compliance/export?export_format=csv", headers=h)
    assert csv_exp.status_code == 200
    assert "X-Checksum-SHA256" in csv_exp.headers

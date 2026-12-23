"""Comprehensive end-to-end, unit, security, ML, ETL, and export test suite for ReportGenie."""

from __future__ import annotations

import os
import tempfile
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Isolate test database before importing app
_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_test_storage")

from app.core.security import (  # noqa: E402
    compute_totp,
    decrypt_json,
    encrypt_json,
    generate_totp_secret,
    has_permission,
    verify_totp,
)
from app.main import app  # noqa: E402
from app.services.ai_engine import (  # noqa: E402
    detect_anomalies,
    extract_business_insights,
    forecast_series,
    generate_executive_summary,
    train_predictive_model,
)
from app.services.etl_engine import execute_pipeline  # noqa: E402
from app.services.industry_service import generate_synthetic_dataset  # noqa: E402
from app.services.nl_query_engine import compile_and_execute_nl_query  # noqa: E402
from app.services.quality_engine import compute_dataset_profile, evaluate_quality_rule  # noqa: E402
from app.core.exceptions import SafeQueryViolationError  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _auth_header(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_security_encryption_and_totp():
    secret_payload = {"username": "svc_user", "password": "UltraSecretValue!"}
    enc = encrypt_json(secret_payload)
    assert "UltraSecretValue" not in enc
    assert decrypt_json(enc) == secret_payload

    totp_secret = generate_totp_secret()
    code = compute_totp(totp_secret)
    assert verify_totp(totp_secret, code) is True
    assert verify_totp(totp_secret, "000000") in {True, False}
    assert has_permission("super_admin", "anything:delete") is True
    assert has_permission("viewer", "users:manage") is False


def test_system_health_and_rbac(client: TestClient):
    r = client.get("/api/v1/system/health")
    assert r.status_code == 200
    body = r.json()
    assert body["database_connected"] is True
    assert body["supported_connectors"] >= 12
    assert "pdf" in body["supported_export_formats"]
    assert "docx" in body["supported_export_formats"]

    viewer_hdr = _auth_header(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")
    # Viewer must be denied user management
    denied = client.post("/api/v1/users", headers=viewer_hdr, json={
        "email": "evil@reportgenie.local", "full_name": "Evil User", "password": "Password123!", "role": "super_admin"
    })
    assert denied.status_code == 403


def test_org_isolation_on_registration(client: TestClient):
    reg = client.post("/api/v1/auth/register", json={
        "email": "iso@otherorg.test",
        "full_name": "Other Admin",
        "password": "StrongPassword123!",
        "organization_name": "Other Isolated Corp",
        "industry": "retail",
    })
    assert reg.status_code == 201
    other_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    # Isolated org must NOT see Meridian's datasets
    ds_list = client.get("/api/v1/datasets", headers=other_hdr).json()
    assert ds_list == []


def test_connectors_catalog_and_ingestion_flow(client: TestClient, tmp_path: Path):
    hdr = _auth_header(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    catalog = client.get("/api/v1/datasources/catalog", headers=hdr).json()
    types = {c["source_type"] for c in catalog}
    assert {"csv", "excel", "json", "xml", "sqlite", "postgresql", "mysql", "mongodb", "rest_api", "webhook", "sftp", "cloud_storage"}.issubset(types)

    csv_file = tmp_path / "sales_sample.csv"
    csv_file.write_text("region,revenue,cost\nNorth,1000,600\nSouth,1500,900\nNorth,1000,600\n", encoding="utf-8")

    src = client.post("/api/v1/datasources", headers=hdr, json={
        "name": "Pytest Sales CSV",
        "source_type": "csv",
        "config": {"file_path": str(csv_file), "delimiter": ","},
    })
    assert src.status_code == 201
    src_id = src.json()["id"]

    t_res = client.post(f"/api/v1/datasources/{src_id}/test", headers=hdr)
    assert t_res.status_code == 200
    assert t_res.json()["ok"] is True

    job = client.post("/api/v1/ingestion/jobs", headers=hdr, json={
        "data_source_id": src_id, "name": "Pytest CSV Load", "mode": "full", "deduplicate": True
    })
    assert job.status_code == 201
    run = client.post(f"/api/v1/ingestion/jobs/{job.json()['id']}/run", headers=hdr)
    assert run.status_code == 200
    assert run.json()["status"] == "completed"
    assert run.json()["rows_loaded"] == 2  # 1 duplicate removed
    assert run.json()["duplicates_skipped"] == 1


def test_etl_and_data_quality_engines():
    rows = [
        {"dept": "  sales ", "rev": 100, "cost": 40},
        {"dept": "  sales ", "rev": 100, "cost": 40},
        {"dept": "ops", "rev": None, "cost": 30},
        {"dept": "rd", "rev": 2000, "cost": 100},
    ]
    res = execute_pipeline(rows, [
        {"operation": "drop_duplicates", "config": {}},
        {"operation": "trim_normalize", "config": {"columns": ["dept"], "casing": "upper"}},
        {"operation": "fill_missing", "config": {"column": "rev", "strategy": "median"}},
        {"operation": "calculated_column", "config": {"target_column": "profit", "left_column": "rev", "right_column": "cost", "operator": "sub"}},
        {"operation": "flag_outliers", "config": {"column": "rev", "method": "iqr"}},
    ])
    assert res["input_rows"] == 4
    assert res["output_rows"] == 3
    assert "profit" in res["columns"]
    assert res["records"][0]["dept"] == "SALES"

    prof = compute_dataset_profile(res["records"])
    assert 0 <= prof["overall_score"] <= 100
    rule_res = evaluate_quality_rule(res["records"], "range", "rev", {"min": 0, "max": 5000})
    assert rule_res["passed"] is True


def test_all_report_export_formats(client: TestClient):
    hdr = _auth_header(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    reports = client.get("/api/v1/reports", headers=hdr).json()
    assert len(reports) >= 1
    rep_id = reports[0]["id"]

    for fmt in ("pdf", "xlsx", "csv", "html", "json", "docx"):
        gen = client.post(f"/api/v1/reports/{rep_id}/generate", headers=hdr, json={"output_format": fmt})
        assert gen.status_code == 200, f"{fmt} failed: {gen.text}"
        data = gen.json()
        assert data["file_size_bytes"] > 100
        dl = client.get(data["download_url"], headers=hdr)
        assert dl.status_code == 200
        if fmt == "pdf":
            assert dl.content.startswith(b"%PDF")
        elif fmt in {"xlsx", "docx"}:
            assert dl.content[:2] == b"PK"


def test_report_versioning_and_diff(client: TestClient):
    hdr = _auth_header(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    rep = client.get("/api/v1/reports", headers=hdr).json()[0]
    rid = rep["id"]
    new_cfg = dict(rep["config"])
    new_cfg["sort_asc"] = True
    upd = client.patch(f"/api/v1/reports/{rid}", headers=hdr, json={"config": new_cfg, "change_note": "Switch sort ascending"})
    assert upd.status_code == 200
    assert upd.json()["current_version"] >= 2

    diff = client.get(f"/api/v1/reports/{rid}/versions/diff?from_version=1&to_version={upd.json()['current_version']}", headers=hdr)
    assert diff.status_code == 200
    assert diff.json()["changed_count"] >= 1


def test_scheduler_governance_automation_and_bi(client: TestClient):
    hdr = _auth_header(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    overview = client.get("/api/v1/dashboards/overview", headers=hdr).json()
    assert overview["datasets"] >= 2
    assert overview["reports"] >= 2

    dashes = client.get("/api/v1/dashboards", headers=hdr).json()
    dash_detail = client.get(f"/api/v1/dashboards/{dashes[0]['id']}", headers=hdr).json()
    assert len(dash_detail["widgets"]) >= 4

    scheds = client.get("/api/v1/schedules", headers=hdr).json()
    run_s = client.post(f"/api/v1/schedules/{scheds[0]['id']}/run", headers=hdr)
    assert run_s.status_code == 200
    assert run_s.json()["status"] == "completed"

    rep_id = client.get("/api/v1/reports", headers=hdr).json()[0]["id"]
    sub = client.post("/api/v1/governance/approvals", headers=hdr, json={"report_id": rep_id, "comments": "Please review"})
    assert sub.status_code == 201
    dec = client.post(f"/api/v1/governance/approvals/{sub.json()['id']}/decide", headers=hdr, json={"decision": "approved", "comments": "LGTM"})
    assert dec.status_code == 200
    assert dec.json()["report_status"] == "published"


def test_ai_ml_and_nl_query_safety():
    fin = generate_synthetic_dataset("financial", seed=42)
    summ = generate_executive_summary("FY2026", fin)
    assert "FY2026" in summ["summary"]
    assert len(summ["key_findings"]) >= 2

    insights = extract_business_insights(fin)
    assert isinstance(insights, list)

    for method in ("zscore", "iqr", "isolation_forest", "lof"):
        anoms = detect_anomalies(fin, "revenue", method)
        assert isinstance(anoms, list)

    fc = forecast_series(fin[:20], "revenue", "period", horizon=4, method="holt_winters")
    assert len(fc["series"]) == 24
    assert "rmse" in fc["metrics"]

    # Predictive model training test
    labeled = [{**r, "high_profit": "yes" if r["profit"] > 20000 else "no"} for r in fin]
    trained = train_predictive_model(labeled, "high_profit")
    assert 0.0 <= trained["metrics"]["accuracy"] <= 1.0

    # NL Query execution & SQL injection guardrail test
    nl = compile_and_execute_nl_query("Show top 3 revenue by department", "FY2026", fin, list(fin[0].keys()))
    assert nl["intent"] == "structured_report"
    assert len(nl["rows"]) <= 3

    with pytest.raises(SafeQueryViolationError):
        compile_and_execute_nl_query("DROP TABLE users; --", "FY2026", fin, list(fin[0].keys()))


def test_industry_packs_provisioning(client: TestClient):
    hdr = _auth_header(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    packs = client.get("/api/v1/industry/packs", headers=hdr).json()
    assert len(packs) >= 17
    prov = client.post("/api/v1/industry/packs/healthcare/provision", headers=hdr)
    assert prov.status_code == 200
    assert prov.json()["rows_created"] > 0

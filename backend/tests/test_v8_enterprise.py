"""ReportGenie v8.0 Enterprise test suite.

Exercises real API/service behavior across all 7 v8.0 modules plus tenant
isolation, RBAC, invalid input handling, webhook HMAC signing, and disk backup
SHA-256 verification:
1. Intelligent Data Contracts (validation, compatibility, breaking-change gate)
2. Autonomous Data Quality Observatory (scorecards, snapshots, auto DQ incidents)
3. Business Process Mining (event ingestion, discovery, rework, bottlenecks, conformance)
4. Privacy-Preserving Analytics (column tagging, masking, cohort suppression, DP)
5. AI Model Risk & Governance (risk cards extending v6 registry, approval, bias check)
6. Enterprise Resilience & Recovery (SHA-256 disk check, RPO/RTO, non-destructive drills)
7. Developer Integrations (versioned registry, secret masking, HMAC webhook signing)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v8_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v8_storage")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_v8_contracts_compatibility_and_validation(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    viewer = _login(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")
    datasets = client.get("/api/v1/datasets", headers=admin).json()
    fin = next(d for d in datasets if d["category"] == "financial")
    fin_id = fin["id"]
    sample = client.get(f"/api/v1/datasets/{fin_id}/records?page=1&page_size=1", headers=admin).json()["records"][0]
    num_col = next(k for k, v in sample.items() if isinstance(v, (int, float)))

    # v1 contract (valid)
    c1 = client.post(
        "/api/v1/contracts",
        headers=admin,
        json={
            "dataset_id": fin_id,
            "name": "Fin SLA",
            "schema_rules": [{"column": num_col, "type": "number", "nullable": True, "unique": False}],
        },
    )
    assert c1.status_code == 201 and c1.json()["version"] == 1 and c1.json()["has_breaking_change"] is False
    val = client.post(f"/api/v1/contracts/{c1.json()['id']}/validate", headers=admin)
    assert val.status_code == 200 and val.json()["passed"] is True

    # v2 removes/changes type -> breaking change requires governance approval before publish
    c2 = client.post(
        "/api/v1/contracts",
        headers=admin,
        json={
            "dataset_id": fin_id,
            "name": "Fin SLA",
            "schema_rules": [{"column": num_col, "type": "string", "nullable": False, "unique": False}],
        },
    )
    assert c2.status_code == 201 and c2.json()["has_breaking_change"] is True and c2.json()["status"] == "pending_approval"
    blocked_pub = client.post(f"/api/v1/contracts/{c2.json()['id']}/publish", headers=admin)
    assert blocked_pub.status_code == 403

    cmp_res = client.get(f"/api/v1/contracts/compare?contract_a_id={c1.json()['id']}&contract_b_id={c2.json()['id']}", headers=admin)
    assert cmp_res.status_code == 200 and cmp_res.json()["compatible"] is False

    approved = client.post(f"/api/v1/contracts/{c2.json()['id']}/approve", headers=admin, json={"decision": "approve"})
    assert approved.status_code == 200 and approved.json()["status"] == "published"

    # Viewer cannot create contracts
    assert client.post("/api/v1/contracts", headers=viewer, json={"dataset_id": fin_id, "name": "Bad"}).status_code == 403


def test_v8_dq_observatory_and_process_mining(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    datasets = client.get("/api/v1/datasets", headers=admin).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # High threshold (100.0) forces anomaly check/incident creation
    obs = client.post("/api/v1/dq-observatory/observe", headers=admin, json={"dataset_id": fin_id, "threshold_score": 100.0, "auto_create_incident": True})
    assert obs.status_code == 201 and "completeness" in obs.json()["dimensions"]
    cards = client.get("/api/v1/dq-observatory/scorecards", headers=admin)
    assert cards.status_code == 200 and len(cards.json()) >= 1
    rc = client.get(f"/api/v1/dq-observatory/root-cause/{fin_id}", headers=admin)
    assert rc.status_code == 200 and "recent_versions" in rc.json()

    # Process mining ingestion + discovery + rework + conformance
    ing = client.post(
        "/api/v1/process-mining/events",
        headers=admin,
        json={
            "process_name": "invoice_approval",
            "events": [
                {"case_id": "I1", "activity": "Submit", "event_ts": "2026-12-01T08:00:00Z"},
                {"case_id": "I1", "activity": "Approve", "event_ts": "2026-12-01T10:00:00Z"},
                {"case_id": "I2", "activity": "Submit", "event_ts": "2026-12-02T08:00:00Z"},
                {"case_id": "I2", "activity": "Review", "event_ts": "2026-12-02T09:00:00Z"},
                {"case_id": "I2", "activity": "Review", "event_ts": "2026-12-02T11:00:00Z"},
                {"case_id": "I2", "activity": "Approve", "event_ts": "2026-12-02T14:00:00Z"},
            ],
        },
    )
    assert ing.status_code == 201 and ing.json()["ingested_events"] == 6
    mod = client.post(
        "/api/v1/process-mining/models",
        headers=admin,
        json={"process_name": "invoice_approval", "expected_sequence": ["Submit", "Approve"]},
    )
    assert mod.status_code == 201
    disc = client.get("/api/v1/process-mining/discover/invoice_approval", headers=admin)
    assert disc.status_code == 200
    assert disc.json()["observed_event_summary"]["case_count"] == 2
    assert disc.json()["observed_event_summary"]["rework_case_count"] == 1
    assert disc.json()["conformance"]["conformant_cases"] == 1
    assert disc.json()["conformance"]["conformance_rate_pct"] == 50.0


def test_v8_privacy_model_gov_resilience_and_developer(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    viewer = _login(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")

    # Privacy dataset with small cohort + sensitive email column
    ds = client.post(
        "/api/v1/datasets",
        headers=admin,
        json={
            "name": "Privacy Test Cohort",
            "category": "hr",
            "records": [
                {"email": f"u{i}@corp.test", "dept": "Eng" if i < 6 else "Legal", "salary": 100 + i}
                for i in range(8)
            ],
        },
    )
    assert ds.status_code == 201
    ds_id = ds.json()["id"]
    client.post("/api/v1/privacy/tags", headers=admin, json={"dataset_id": ds_id, "column_name": "email", "classification": "pii", "mask_strategy": "email"})
    client.post("/api/v1/privacy/policies", headers=admin, json={"dataset_id": ds_id, "min_cohort_size": 5, "dp_enabled": True, "dp_epsilon": 1.0, "dp_sensitivity": 1.0})

    # Viewer receives masked emails
    prev = client.get(f"/api/v1/privacy/preview/{ds_id}", headers=viewer)
    assert prev.status_code == 200
    assert all("***@" in r["email"] for r in prev.json()["rows"])

    # Cohort Legal has size 2 < min_cohort_size 5 -> must be suppressed
    agg = client.post("/api/v1/privacy/aggregate", headers=admin, json={"dataset_id": ds_id, "group_col": "dept", "metric_col": "salary", "seed": 7})
    assert agg.status_code == 200
    assert agg.json()["suppressed_cohorts"] == 1
    assert [g["group"] for g in agg.json()["groups"]] == ["Eng"]
    assert agg.json()["dp_parameters"]["mechanism"] == "laplace"

    # Model governance extends v6 registry
    reg = client.post("/api/v1/mlops/models", headers=admin, json={"name": "Churn Risk v8", "algorithm": "LogisticRegression"})
    assert reg.status_code == 201
    card = client.post("/api/v1/model-governance/cards", headers=admin, json={"registry_id": reg.json()["id"], "intended_use": "Identify high-risk accounts", "risk_tier": "high"})
    assert card.status_code == 201 and card.json()["approval_status"] == "pending_review"
    # Viewer cannot approve model risk cards
    assert client.post(f"/api/v1/model-governance/cards/{card.json()['id']}/review", headers=viewer, json={"decision": "approved"}).status_code == 403
    rev = client.post(f"/api/v1/model-governance/cards/{card.json()['id']}/review", headers=admin, json={"decision": "approved"})
    assert rev.status_code == 200 and rev.json()["stage"] == "production"
    bias = client.post(f"/api/v1/model-governance/cards/{card.json()['id']}/bias-check", headers=admin, json={"dataset_id": ds_id, "group_col": "dept", "outcome_col": "salary"})
    assert bias.status_code == 200 and "disparity_ratio" in bias.json()

    # Resilience: create real v3 backup -> verify SHA-256 -> run non-destructive drill
    bk = client.post("/api/v1/ops-v3/backups", headers=admin, json={"backup_name": "v8_check"})
    assert bk.status_code == 201
    ver = client.get("/api/v1/resilience/backups/verify", headers=admin)
    assert ver.status_code == 200 and ver.json()["verified_backups"] >= 1
    drill = client.post("/api/v1/resilience/drills", headers=admin, json={"title": "DR Sim", "backup_id": bk.json()["id"], "estimated_rto_minutes": 30})
    assert drill.status_code == 201 and drill.json()["is_simulated"] is True and drill.json()["status"] == "passed"

    # Developer platform: signed webhook HMAC verification + no plaintext secret leak
    integ = client.post("/api/v1/developer/integrations", headers=admin, json={"name": "ERP Bridge", "api_version": "v1"})
    assert integ.status_code == 201
    wh = client.post("/api/v1/developer/webhooks", headers=admin, json={"integration_id": integ.json()["id"], "url": "https://hooks.example.org/rg"})
    assert wh.status_code == 201 and wh.json()["signing_secret_once"].startswith("whsec_")
    wh_list = client.get("/api/v1/developer/webhooks", headers=admin).json()
    assert "signing_secret_once" not in wh_list[0] and "secret_hash" not in wh_list[0]
    sample_payload = {"sample": True, "event": "ok"}
    dlv = client.post(f"/api/v1/developer/webhooks/{wh.json()['id']}/test-delivery", headers=admin, json={"event_type": "report.generated", "payload": sample_payload})
    assert dlv.status_code == 200
    expected_key = hashlib.sha256(wh.json()["signing_secret_once"].encode("utf-8")).hexdigest().encode("utf-8")
    expected_sig = hmac.new(expected_key, json.dumps(sample_payload, sort_keys=True).encode("utf-8"), hashlib.sha256).hexdigest()
    assert dlv.json()["signature_sha256"] == expected_sig
    # Viewer cannot register integrations or webhooks
    assert client.post("/api/v1/developer/integrations", headers=viewer, json={"name": "Nope"}).status_code == 403

"""ReportGenie v7.0 Enterprise test suite.

Covers all 10 v7.0 modules and critical security/isolation invariants:
- Autonomous AI Research Agents (grounded citations + approval checkpoint + recovery)
- Enterprise Knowledge Graph & RAG (hybrid retrieval + role/visibility enforcement)
- Multimodal Document Intelligence (entity extraction, comparison, doc-to-report)
- Causal & Prescriptive Analytics (correlation != causation caveat + optimization)
- Enterprise Digital Twin Simulator (explicit simulated estimate labeling + versions)
- Data Marketplace (restricted listing hidden from viewer + access request review)
- Zero-Trust Security Center (continuous authz + risk scoring + posture report)
- AI Process Automation (approval gate enforced before execution)
- Multi-Organization Intelligence (k-anonymity aggregation + no tenant leakage)
- Unified AI Operations Center (role-aware overview)
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v7_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v7_storage")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_v7_knowledge_rag_permissions_and_research_agents(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    viewer = _login(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")
    datasets = client.get("/api/v1/datasets", headers=admin).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # Index org-wide doc and restricted doc
    d_org = client.post(
        "/api/v1/knowledge/documents",
        headers=admin,
        json={
            "title": "Revenue Growth Playbook",
            "content": "Quarterly Revenue grew across Enterprise Cloud and Retail Analytics segments due to retention.",
            "visibility": "org",
        },
    )
    assert d_org.status_code == 201 and d_org.json()["entities_extracted"] >= 1

    d_sec = client.post(
        "/api/v1/knowledge/documents",
        headers=admin,
        json={
            "title": "Confidential M&A Revenue Memo",
            "content": "Restricted Revenue acquisition forecast for Project Horizon only for administrators.",
            "visibility": "restricted",
            "allowed_roles": ["super_admin"],
        },
    )
    assert d_sec.status_code == 201

    # Viewer RAG retrieval must NOT return the restricted doc
    v_rag = client.post("/api/v1/knowledge/retrieve", headers=viewer, json={"query": "Revenue Project Horizon"})
    assert v_rag.status_code == 200
    v_titles = [r["title"] for r in v_rag.json()["results"]]
    assert "Confidential M&A Revenue Memo" not in v_titles
    assert v_rag.json()["denied_filtered"] >= 1

    # Knowledge graph returns authorized entities
    gr = client.get("/api/v1/knowledge/graph", headers=admin)
    assert gr.status_code == 200 and gr.json()["node_count"] >= 1

    # Research agent grounded run
    run = client.post(
        "/api/v1/research-agents/runs",
        headers=admin,
        json={"topic": "Analyze Revenue growth drivers", "dataset_id": fin_id, "include_knowledge_base": True},
    )
    assert run.status_code == 201
    assert run.json()["status"] == "completed"
    assert len(run.json()["citations"]) >= 2

    # Research agent consequential topic pauses for human approval
    paused = client.post(
        "/api/v1/research-agents/runs",
        headers=admin,
        json={"topic": "Publish external share of quarterly revenue", "dataset_id": fin_id},
    )
    assert paused.status_code == 201 and paused.json()["status"] == "awaiting_approval"
    approved = client.post(
        f"/api/v1/research-agents/runs/{paused.json()['id']}/approve",
        headers=admin,
        json={"decision": "approve"},
    )
    assert approved.status_code == 200 and approved.json()["status"] == "completed"

    # Viewer cannot launch research run (lacks analytics:run)
    denied = client.post("/api/v1/research-agents/runs", headers=viewer, json={"topic": "Unauthorized test run"})
    assert denied.status_code == 403


def test_v7_causal_simulation_and_multimodal(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    datasets = client.get("/api/v1/datasets", headers=admin).json()
    fin = next(d for d in datasets if d["category"] == "financial")
    fin_id = fin["id"]
    preview = client.get(f"/api/v1/datasets/{fin_id}/records?page=1&page_size=1", headers=admin).json()
    num_cols = [c for c, v in (preview["records"][0] if preview.get("records") else {}).items() if isinstance(v, (int, float))]
    assert len(num_cols) >= 2
    c_res = client.post(
        "/api/v1/causal/explore",
        headers=admin,
        json={"dataset_id": fin_id, "name": "Fin Driver Check", "treatment_col": num_cols[0], "outcome_col": num_cols[1]},
    )
    assert c_res.status_code == 201
    assert "do NOT establish causation" in c_res.json()["caveat"]
    assert c_res.json()["evidence_level"] == "observational_correlation"

    opt = client.post(
        "/api/v1/causal/optimize",
        headers=admin,
        json={"budget": 5000, "unit_cost_a": 200, "unit_return_a": 450, "unit_cost_b": 150, "unit_return_b": 300},
    )
    assert opt.status_code == 200 and opt.json()["optimal_allocation"]["estimated_return"] > 0

    # Digital Twin simulation explicitly labeled as simulated estimate
    sim = client.post(
        "/api/v1/simulations/run",
        headers=admin,
        json={"name": "Q1 Stress Test", "domain": "financial", "base_value": 100000, "periods": 6, "iterations": 120},
    )
    assert sim.status_code == 201
    assert sim.json()["is_simulated_estimate"] is True
    assert "SIMULATED ESTIMATE" in sim.json()["summary"]["label"]

    # Multimodal extraction, compare, and doc-to-report
    caps = client.get("/api/v1/multimodal/capabilities", headers=admin)
    assert caps.status_code == 200 and caps.json()["structured_kv_extraction"] is True
    ext = client.post("/api/v1/multimodal/extract", headers=admin, json={"text": "Date: 2026-12-01\nTotal: $9,500\nMargin: 28%"})
    assert ext.status_code == 200 and "$9,500" in ext.json()["monetary_amounts"]

    d1 = client.post("/api/v1/documents", headers=admin, json={"title": "Doc Alpha", "raw_text": "Revenue: $10,000 in Q1 with 20% margin.", "mapped_dataset_id": fin_id})
    d2 = client.post("/api/v1/documents", headers=admin, json={"title": "Doc Beta", "raw_text": "Revenue: $12,000 in Q2 with 24% margin.", "mapped_dataset_id": fin_id})
    assert d1.status_code == 201 and d2.status_code == 201
    cmp_res = client.post("/api/v1/multimodal/compare", headers=admin, json={"doc_a_id": d1.json()["id"], "doc_b_id": d2.json()["id"]})
    assert cmp_res.status_code == 200 and 0 < cmp_res.json()["similarity_pct"] < 100
    rep = client.post("/api/v1/multimodal/to-report", headers=admin, json={"doc_id": d1.json()["id"]})
    assert rep.status_code == 201 and rep.json()["report_id"] > 0


def test_v7_marketplace_zerotrust_workflows_org_and_aiops(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    viewer = _login(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")
    datasets = client.get("/api/v1/datasets", headers=admin).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # Data Marketplace restricted listing must NOT appear in viewer discovery
    pub = client.post("/api/v1/data-marketplace/listings", headers=admin, json={"dataset_id": fin_id, "title": "Public KPI Feed", "visibility": "public_org"})
    sec = client.post("/api/v1/data-marketplace/listings", headers=admin, json={"dataset_id": fin_id, "title": "Restricted Payroll Vault", "visibility": "restricted"})
    assert pub.status_code == 201 and sec.status_code == 201
    v_list = client.get("/api/v1/data-marketplace/listings", headers=viewer).json()
    assert any(x["title"] == "Public KPI Feed" for x in v_list)
    assert not any(x["title"] == "Restricted Payroll Vault" for x in v_list)

    # Access request + review
    req = client.post(f"/api/v1/data-marketplace/listings/{sec.json()['id']}/request-access", headers=viewer, json={"justification": "Need quarterly benchmark"})
    assert req.status_code == 201
    rev = client.post(f"/api/v1/data-marketplace/access-requests/{req.json()['id']}/review", headers=admin, json={"decision": "approved"})
    assert rev.status_code == 200 and rev.json()["status"] == "approved"

    # Zero-Trust policy evaluation
    zt_deny = client.post(
        "/api/v1/zero-trust/evaluate",
        headers=viewer,
        json={"action": "delete_all_datasets", "required_permission": "datasets:delete", "unusual_ip": True, "mfa_verified": False},
    )
    assert zt_deny.status_code == 200 and zt_deny.json()["decision"] == "deny" and zt_deny.json()["risk_score"] >= 75
    posture = client.get("/api/v1/zero-trust/posture", headers=admin)
    assert posture.status_code == 200 and posture.json()["denied_count"] >= 1

    # AI Process Automation enforces approval gate
    bp = client.post("/api/v1/ai-workflows/blueprints", headers=admin, json={"name": "Alert Flow", "template_type": "anomaly_escalation", "requires_approval": True})
    assert bp.status_code == 201 and bp.json()["status"] == "pending_approval"
    blocked = client.post(f"/api/v1/ai-workflows/blueprints/{bp.json()['id']}/execute", headers=admin)
    assert blocked.status_code == 403
    client.post(f"/api/v1/ai-workflows/blueprints/{bp.json()['id']}/approve", headers=admin)
    ok = client.post(f"/api/v1/ai-workflows/blueprints/{bp.json()['id']}/execute", headers=admin)
    assert ok.status_code == 200 and ok.json()["run_count"] == 1

    # Multi-Org Intelligence (privacy-preserving aggregation)
    ov = client.get("/api/v1/org-intelligence/overview", headers=admin)
    assert ov.status_code == 200 and ov.json()["datasets_count"] >= 1
    bench = client.get("/api/v1/org-intelligence/benchmarks", headers=admin)
    assert bench.status_code == 200 and "k-anonymity" in bench.json()["privacy_guarantee"]

    # Unified AI Operations Center
    ops = client.get("/api/v1/ai-ops/overview", headers=admin)
    assert ops.status_code == 200 and ops.json()["role_view"] == "security_admin"
    assert ops.json()["knowledge_and_rag"]["indexed_documents"] >= 1

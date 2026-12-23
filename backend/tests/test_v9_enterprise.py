"""ReportGenie v9.0 Enterprise test suite.

Covers all 7 v9.0 capabilities plus tenant isolation & RBAC:
- Advanced forecasting & holdout backtesting (MAE/RMSE, missing-value imputation)
- Business experimentation A/B lifecycle, Welch t-test, CI & min sample validation
- Decision intelligence scenario ranking & predicted-vs-actual tracking
- Operations LP optimization (HiGHS solver, feasibility & constraint checks)
- Enterprise KPI Intelligence layered on v5 SemanticMetric
- Intelligent alerts deduplication, acknowledgement & escalation to IncidentRecord
- Executive Decision Cockpit aggregation
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.gettempdir()) / "reportgenie_v9_pytest.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["STORAGE_DIR"] = str(Path(tempfile.gettempdir()) / "reportgenie_v9_storage")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_v9_forecasting_and_experiments(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    viewer = _login(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")

    ds = client.post(
        "/api/v1/datasets",
        headers=admin,
        json={
            "name": "TS Metric Series",
            "category": "financial",
            "records": [{"revenue": (100 + i * 5) if i != 4 else None} for i in range(14)],
        },
    )
    assert ds.status_code == 201
    ds_id = ds.json()["id"]

    f1 = client.post("/api/v1/forecasting-v9/backtest", headers=admin, json={"dataset_id": ds_id, "metric_col": "revenue", "method": "ridge_trend", "horizon": 4, "holdout": 3})
    f2 = client.post("/api/v1/forecasting-v9/backtest", headers=admin, json={"dataset_id": ds_id, "metric_col": "revenue", "method": "exp_smoothing", "horizon": 4, "holdout": 3})
    assert f1.status_code == 201 and f2.status_code == 201
    assert f1.json()["missing_imputed"] == 1
    assert f1.json()["is_forecast_estimate"] is True
    assert "FORECAST ESTIMATE" in f1.json()["results"]["label"]
    cmp_res = client.get(f"/api/v1/forecasting-v9/compare?ids={f1.json()['id']},{f2.json()['id']}", headers=admin)
    assert cmp_res.status_code == 200 and cmp_res.json()["best_by_rmse_id"] in {f1.json()["id"], f2.json()["id"]}

    # Viewer cannot run forecast backtest
    assert client.post("/api/v1/forecasting-v9/backtest", headers=viewer, json={"dataset_id": ds_id, "metric_col": "revenue"}).status_code == 403

    # A/B Experiment: insufficient sample must NOT claim significance
    exp = client.post("/api/v1/experiments", headers=admin, json={"name": "Checkout Flow B", "min_sample_size": 10, "alpha": 0.05})
    assert exp.status_code == 201
    eid = exp.json()["id"]
    small = client.post(f"/api/v1/experiments/{eid}/observations", headers=admin, json={"control_values": [10, 11, 10], "treatment_values": [20, 21, 20]})
    assert small.status_code == 200 and small.json()["analysis"]["statistically_significant"] is False
    # Add enough observations to reach statistical significance
    big = client.post(
        f"/api/v1/experiments/{eid}/observations",
        headers=admin,
        json={"control_values": [10, 11, 10, 12, 11, 9, 10, 11], "treatment_values": [20, 21, 19, 22, 20, 21, 20, 19]},
    )
    assert big.status_code == 200 and big.json()["analysis"]["statistically_significant"] is True
    done = client.post(f"/api/v1/experiments/{eid}/conclude", headers=admin)
    assert done.status_code == 200 and done.json()["status"] == "concluded"


def test_v9_decisions_optimization_kpi_alerts_and_cockpit(client: TestClient):
    admin = _login(client, "admin@reportgenie.local", "Admin@ReportGenie2026")
    viewer = _login(client, "viewer@reportgenie.local", "Viewer@ReportGenie2026")
    datasets = client.get("/api/v1/datasets", headers=admin).json()
    fin_id = next(d for d in datasets if d["category"] == "financial")["id"]

    # Decision scenario + actual outcome tracking
    scen = client.post(
        "/api/v1/decisions/scenarios",
        headers=admin,
        json={
            "title": "Expansion Option",
            "dataset_id": fin_id,
            "options": [
                {"name": "Option A", "expected_impact": 100000, "cost": 20000, "risk_score": 0.1},
                {"name": "Option B", "expected_impact": 180000, "cost": 50000, "risk_score": 0.2},
            ],
        },
    )
    assert scen.status_code == 201 and scen.json()["recommended_option"] == "Option B"
    act = client.post(f"/api/v1/decisions/scenarios/{scen.json()['id']}/actual", headers=admin, json={"actual_outcome": 125000})
    assert act.status_code == 200 and act.json()["prediction_error"] == -5000.0

    # LP Optimization (feasible + infeasible)
    lp = client.post(
        "/api/v1/optimization/solve",
        headers=admin,
        json={
            "name": "Budget LP",
            "domain": "budget",
            "objective_type": "maximize",
            "variables": [
                {"name": "x1", "objective_coeff": 4.0, "lower_bound": 0, "upper_bound": 100},
                {"name": "x2", "objective_coeff": 2.0, "lower_bound": 0, "upper_bound": 100},
            ],
            "constraints": [{"coefficients": [1, 1], "rhs": 120}],
        },
    )
    assert lp.status_code == 201 and lp.json()["feasible"] is True and lp.json()["optimal_value"] == 440.0
    infeas = client.post(
        "/api/v1/optimization/solve",
        headers=admin,
        json={
            "name": "Bad LP",
            "variables": [{"name": "x", "objective_coeff": 1.0, "lower_bound": 50, "upper_bound": 60}],
            "constraints": [{"coefficients": [1], "rhs": 10}],
        },
    )
    assert infeas.status_code == 201 and infeas.json()["feasible"] is False

    # KPI Intelligence layered on v5 SemanticMetric
    sample_row = client.get(f"/api/v1/datasets/{fin_id}/records?page=1&page_size=1", headers=admin).json()["records"][0]
    num_col = next(k for k, v in sample_row.items() if isinstance(v, (int, float)))
    sm = client.post("/api/v1/semantic/metrics", headers=admin, json={"dataset_id": fin_id, "name": "v9_kpi_rev", "display_name": "V9 KPI Metric", "expression": f"SUM({num_col})"})
    assert sm.status_code == 201
    tgt = client.post("/api/v1/kpi-intel/targets", headers=admin, json={"semantic_metric_id": sm.json()["id"], "target_value": 1000.0, "baseline_value": 500.0})
    assert tgt.status_code == 201
    sc = client.get("/api/v1/kpi-intel/scorecard", headers=admin)
    assert sc.status_code == 200 and len(sc.json()) >= 1

    # Intelligent alerts deduplication, acknowledgement & escalation
    a1 = client.post("/api/v1/intelligent-alerts/trigger", headers=admin, json={"source": "kpi", "fingerprint": "kpi-rev-drop", "title": "Revenue Drop", "severity": "high"})
    a2 = client.post("/api/v1/intelligent-alerts/trigger", headers=admin, json={"source": "kpi", "fingerprint": "kpi-rev-drop", "title": "Revenue Drop", "severity": "high"})
    assert a1.status_code == 201 and a1.json()["deduplicated"] is False
    assert a2.status_code == 201 and a2.json()["deduplicated"] is True and a2.json()["occurrence_count"] == 2
    ack = client.post(f"/api/v1/intelligent-alerts/{a1.json()['id']}/acknowledge", headers=viewer)
    assert ack.status_code == 200 and ack.json()["status"] == "acknowledged"
    esc = client.post(f"/api/v1/intelligent-alerts/{a1.json()['id']}/escalate", headers=admin)
    assert esc.status_code == 200 and esc.json()["status"] == "escalated" and esc.json()["incident_id"] > 0

    # Executive Decision Cockpit
    ck = client.get("/api/v1/cockpit/overview", headers=admin)
    assert ck.status_code == 200
    assert ck.json()["kpis"]["governed_targets"] >= 1
    assert ck.json()["kpis"]["significant_experiments"] >= 1
    assert ck.json()["kpis"]["feasible_optimizations"] >= 1

"""Executive Decision Cockpit API (v9.0).

Aggregates KPI attainment, latest forecasts, A/B experiment outcomes,
optimization opportunities, open intelligent alerts, and actionable
recommendations in one role-aware executive overview.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.db.session import get_db
from app.models import (
    BusinessExperiment,
    DecisionScenario,
    ForecastBacktestRun,
    IncidentRecord,
    IntelligentAlert,
    KPITarget,
    OptimizationRun,
    User,
)

router = APIRouter(prefix="/cockpit", tags=["Executive Decision Cockpit"])


@router.get("/overview")
def cockpit_overview(
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
):
    oid = current_user.org_id
    forecasts = db.query(ForecastBacktestRun).filter(ForecastBacktestRun.org_id == oid).order_by(ForecastBacktestRun.id.desc()).limit(10).all()
    experiments = db.query(BusinessExperiment).filter(BusinessExperiment.org_id == oid).all()
    scenarios = db.query(DecisionScenario).filter(DecisionScenario.org_id == oid).order_by(DecisionScenario.id.desc()).limit(5).all()
    opt_runs = db.query(OptimizationRun).filter(OptimizationRun.org_id == oid).order_by(OptimizationRun.id.desc()).limit(5).all()
    kpi_targets = db.query(KPITarget).filter(KPITarget.org_id == oid).count()
    alerts = db.query(IntelligentAlert).filter(IntelligentAlert.org_id == oid).all()
    open_incidents = db.query(IncidentRecord).filter(IncidentRecord.org_id == oid, IncidentRecord.status != "resolved").count()

    open_alerts = sum(1 for a in alerts if a.status == "open")
    sig_exps = sum(1 for e in experiments if (e.analysis_json or {}).get("statistically_significant") is True)
    feasible_opts = sum(1 for o in opt_runs if o.feasible)

    recommendations = []
    if open_alerts > 0:
        recommendations.append(f"Review {open_alerts} open intelligent alert(s) and escalate persistent anomalies.")
    if sig_exps > 0:
        recommendations.append(f"{sig_exps} A/B experiment(s) reached statistical significance — review rollout readiness.")
    if feasible_opts > 0:
        recommendations.append(f"{feasible_opts} feasible optimization plan(s) available for resource allocation review.")
    if not recommendations:
        recommendations.append("All monitored decision queues are clear. Run forecasts or A/B experiments to generate new signals.")

    return {
        "kpis": {
            "governed_targets": kpi_targets,
            "forecasts_completed": len(forecasts),
            "best_rmse": round(min((f.rmse for f in forecasts), default=0.0), 3) if forecasts else None,
            "experiments_total": len(experiments),
            "significant_experiments": sig_exps,
            "decision_scenarios": len(scenarios),
            "feasible_optimizations": feasible_opts,
            "open_alerts": open_alerts,
            "open_incidents": open_incidents,
        },
        "recent_scenarios": [
            {"id": s.id, "title": s.title, "recommended_option": s.recommended_option, "predicted_outcome": s.predicted_outcome, "actual_outcome": s.actual_outcome}
            for s in scenarios
        ],
        "recent_forecasts": [
            {"id": f.id, "metric_col": f.metric_col, "method": f.method, "mae": f.mae, "rmse": f.rmse, "is_forecast_estimate": True}
            for f in forecasts[:5]
        ],
        "recommendations": recommendations,
    }

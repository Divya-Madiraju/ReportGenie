"""Idempotent realistic enterprise seed data for immediate ReportGenie exploration."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.connectors.base import _infer_value_type
from app.core.security import ROLE_HIERARCHY, ROLES_PERMISSIONS, hash_password
from app.models import (
    AutomationRule,
    ConnectionCredential,
    ConnectorConfig,
    Dashboard,
    DashboardWidget,
    DataQualityRule,
    DataSource,
    Notification,
    Organization,
    Permission,
    ReportDefinition,
    ReportSchedule,
    ReportTemplate,
    ReportVersion,
    Role,
    Team,
    User,
)
from app.services.ai_engine import detect_anomalies, extract_business_insights
from app.services.industry_service import generate_synthetic_dataset
from app.services.ingestion_engine import ensure_dataset, save_dataset_version
from app.services.quality_engine import compute_dataset_profile
from app.services.scheduler_service import compute_next_run
from app.models import AnomalyRecord, BusinessInsight


def seed_initial_data(db: Session) -> None:
    if db.query(Organization).first():
        return

    # 1. Roles & permissions catalog
    for rname in ROLE_HIERARCHY:
        db.add(Role(name=rname, display_name=rname.replace("_", " ").title(), description=f"System role: {rname}"))
    seen_perms = set()
    for plist in ROLES_PERMISSIONS.values():
        for code in plist:
            if code != "*" and code not in seen_perms:
                seen_perms.add(code)
                db.add(Permission(code=code, domain=code.split(":")[0], description=f"Allows {code}"))

    # 2. Organization & Teams
    org = Organization(name="Meridian Enterprise Analytics", slug="meridian-analytics", industry="financial", timezone="UTC")
    db.add(org)
    db.flush()

    t_bi = Team(org_id=org.id, name="Business Intelligence", department="Analytics", description="Core reporting & BI team")
    t_fin = Team(org_id=org.id, name="Financial Planning", department="Finance", description="FP&A and executive reporting")
    db.add_all([t_bi, t_fin])
    db.flush()

    # 3. Users (demo accounts for RBAC evaluation)
    admin = User(
        org_id=org.id, team_id=t_bi.id, email="admin@reportgenie.local",
        full_name="Divya Madiraju", password_hash=hash_password("Admin@ReportGenie2026"),
        role="super_admin", job_title="Principal Platform Architect",
    )
    analyst = User(
        org_id=org.id, team_id=t_bi.id, email="analyst@reportgenie.local",
        full_name="Alex Rivera", password_hash=hash_password("Analyst@ReportGenie2026"),
        role="data_analyst", job_title="Senior BI Analyst",
    )
    viewer = User(
        org_id=org.id, team_id=t_fin.id, email="viewer@reportgenie.local",
        full_name="Jordan Chen", password_hash=hash_password("Viewer@ReportGenie2026"),
        role="viewer", job_title="Executive Stakeholder",
    )
    db.add_all([admin, analyst, viewer])
    db.flush()

    # 4. Data Sources
    ds_fin_src = DataSource(
        org_id=org.id, name="ERP Financial CSV Feed", source_type="csv",
        description="Synthetic FY2026 ledger feed (demonstration dataset)",
        status="connected", is_enabled=True, refresh_interval_minutes=60, created_by=admin.id,
    )
    ds_ret_src = DataSource(
        org_id=org.id, name="POS Retail JSON Webhook", source_type="webhook",
        description="Simulated store-level sales ingestion endpoint",
        status="connected", is_enabled=True, refresh_interval_minutes=15, created_by=analyst.id,
    )
    db.add_all([ds_fin_src, ds_ret_src])
    db.flush()
    db.add(ConnectorConfig(data_source_id=ds_fin_src.id, config_json={"delimiter": ",", "encoding": "utf-8"}))
    db.add(ConnectionCredential(data_source_id=ds_fin_src.id, auth_type="none"))
    db.add(ConnectorConfig(data_source_id=ds_ret_src.id, config_json={"webhook_key": "pos-retail-demo"}))
    db.add(ConnectionCredential(data_source_id=ds_ret_src.id, auth_type="api_key"))

    # 5. Datasets (Synthetic Financial + Retail + Marketing)
    fin_rows = generate_synthetic_dataset("financial", seed=42)
    fin_ds = ensure_dataset(db, org.id, "FY2026 Financial Ledger", ds_fin_src.id, "financial", admin.id)
    fin_ds.description = "Synthetic FY2026 departmental revenue, expenses, budget, and profit ledger."
    fin_schema = [{"name": k, "type": _infer_value_type([r.get(k) for r in fin_rows])} for k in fin_rows[0].keys()]
    save_dataset_version(db, fin_ds, fin_rows, fin_schema, "Initial synthetic seed", admin.id)
    fin_ds.quality_score = compute_dataset_profile(fin_rows, fin_ds.last_refreshed_at)["overall_score"]

    ret_rows = generate_synthetic_dataset("retail", seed=17)
    ret_ds = ensure_dataset(db, org.id, "Retail Store Sales 2026", ds_ret_src.id, "retail", analyst.id)
    ret_ds.description = "Synthetic multi-branch retail sales, units sold, inventory, and returns."
    ret_schema = [{"name": k, "type": _infer_value_type([r.get(k) for r in ret_rows])} for k in ret_rows[0].keys()]
    save_dataset_version(db, ret_ds, ret_rows, ret_schema, "Initial synthetic seed", analyst.id)
    ret_ds.quality_score = compute_dataset_profile(ret_rows, ret_ds.last_refreshed_at)["overall_score"]

    # 6. Data Quality Rules
    db.add_all([
        DataQualityRule(org_id=org.id, dataset_id=fin_ds.id, name="Revenue Non-Null", rule_type="not_null", column_name="revenue", severity="high"),
        DataQualityRule(org_id=org.id, dataset_id=fin_ds.id, name="Positive Revenue Range", rule_type="range", column_name="revenue", params_json={"min": 0}, severity="high"),
        DataQualityRule(org_id=org.id, dataset_id=ret_ds.id, name="Sales Non-Null", rule_type="not_null", column_name="sales_amount", severity="medium"),
    ])

    # 7. Prebuilt Report Templates across industries
    templates = [
        ("Executive Financial P&L", "financial", "financial", "Revenue, expense, profit, and budget variance summary."),
        ("Retail Branch Performance", "sales", "retail", "Branch-by-branch sales revenue, units sold, and stock levels."),
        ("Healthcare Utilization Summary", "operational", "healthcare", "Department appointments, wait times, and bed utilization."),
        ("Education Academic Progress", "performance", "education", "Term scores, attendance rates, and pass rates by department."),
        ("HR Workforce & Attrition", "operational", "hr", "Headcount, attendance, open roles, and attrition monitoring."),
        ("Marketing Campaign ROI", "marketing", "marketing", "Channel spend, leads, conversions, and attributed revenue."),
        ("Operations SLA Compliance", "operational", "operations", "On-time completion, SLA compliance, and cycle times."),
    ]
    for name, cat, ind, desc in templates:
        db.add(ReportTemplate(org_id=None, name=name, category=cat, industry=ind, description=desc, is_prebuilt=True, is_shared=True, definition_json={"report_type": cat, "industry": ind}))

    # 8. Starter Report Definitions
    rep_fin = ReportDefinition(
        org_id=org.id, dataset_id=fin_ds.id, name="Departmental Revenue & Profit Summary",
        report_type="financial", industry="financial",
        description="Executive summary of revenue, expenses, and net profit grouped by department.",
        config_json={
            "columns": ["department", "revenue", "expense", "profit", "budget"],
            "group_by": ["department"],
            "aggregations": {"revenue": "sum", "expense": "sum", "profit": "sum"},
            "sort_by": "revenue",
            "sort_asc": False,
            "kpis": [
                {"column": "revenue", "agg": "sum", "label": "Total Revenue", "prefix": "$"},
                {"column": "profit", "agg": "sum", "label": "Net Profit", "prefix": "$"},
                {"column": "expense", "agg": "sum", "label": "Total Expenses", "prefix": "$"},
            ],
            "chart": {"x_axis": "department", "y_axis": "revenue"},
        },
        status="published", current_version=1, owner_id=admin.id,
    )
    rep_ret = ReportDefinition(
        org_id=org.id, dataset_id=ret_ds.id, name="Retail Branch Sales Performance",
        report_type="sales", industry="retail",
        description="Multi-branch sales volume, units sold, and inventory position.",
        config_json={
            "columns": ["branch", "sales_amount", "units_sold", "inventory_remaining"],
            "group_by": ["branch"],
            "aggregations": {"sales_amount": "sum", "units_sold": "sum"},
            "sort_by": "sales_amount",
            "sort_asc": False,
            "chart": {"x_axis": "branch", "y_axis": "sales_amount"},
        },
        status="draft", current_version=1, owner_id=analyst.id,
    )
    db.add_all([rep_fin, rep_ret])
    db.flush()
    db.add(ReportVersion(report_id=rep_fin.id, version=1, config_json=rep_fin.config_json, change_note="Initial published version", approval_status="approved", created_by=admin.id))
    db.add(ReportVersion(report_id=rep_ret.id, version=1, config_json=rep_ret.config_json, change_note="Initial draft", created_by=analyst.id))

    # 9. Schedule
    db.add(ReportSchedule(
        org_id=org.id, report_id=rep_fin.id, name="Weekly Executive Finance Pack",
        frequency="weekly", cron_expression="0 8 * * 1", timezone="UTC",
        output_formats_json=["pdf", "xlsx"], channels_json=["in_app"],
        next_run_at=compute_next_run("weekly", "UTC"), created_by=admin.id,
    ))

    # 10. Executive BI Dashboard & Widgets
    dash = Dashboard(org_id=org.id, name="Executive Performance Overview", category="executive", description="Real-time KPIs across financial and retail operations (synthetic seed data).", is_default=True, is_shared=True, owner_id=admin.id)
    db.add(dash)
    db.flush()
    db.add_all([
        DashboardWidget(dashboard_id=dash.id, dataset_id=fin_ds.id, title="Total Revenue", widget_type="kpi", config_json={"metric_column": "revenue", "agg": "sum", "prefix": "$"}, position_x=0, position_y=0, width=3, height=2),
        DashboardWidget(dashboard_id=dash.id, dataset_id=fin_ds.id, title="Net Profit", widget_type="kpi", config_json={"metric_column": "profit", "agg": "sum", "prefix": "$"}, position_x=3, position_y=0, width=3, height=2),
        DashboardWidget(dashboard_id=dash.id, dataset_id=ret_ds.id, title="Retail Sales Volume", widget_type="kpi", config_json={"metric_column": "sales_amount", "agg": "sum", "prefix": "$"}, position_x=6, position_y=0, width=3, height=2),
        DashboardWidget(dashboard_id=dash.id, dataset_id=ret_ds.id, title="Units Sold", widget_type="kpi", config_json={"metric_column": "units_sold", "agg": "sum"}, position_x=9, position_y=0, width=3, height=2),
        DashboardWidget(dashboard_id=dash.id, dataset_id=fin_ds.id, title="Revenue by Department", widget_type="bar", config_json={"x_axis": "department", "y_axis": "revenue", "agg": "sum"}, position_x=0, position_y=2, width=6, height=4),
        DashboardWidget(dashboard_id=dash.id, dataset_id=fin_ds.id, title="Revenue Trend Over Periods", widget_type="area", config_json={"x_axis": "period", "y_axis": "revenue", "agg": "sum"}, position_x=6, position_y=2, width=6, height=4),
        DashboardWidget(dashboard_id=dash.id, dataset_id=ret_ds.id, title="Sales Share by Branch", widget_type="donut", config_json={"x_axis": "branch", "y_axis": "sales_amount", "agg": "sum"}, position_x=0, position_y=6, width=5, height=4),
        DashboardWidget(dashboard_id=dash.id, dataset_id=ret_ds.id, title="Recent Retail Transactions", widget_type="table", config_json={"limit": 10}, position_x=5, position_y=6, width=7, height=4),
    ])

    # 11. Pre-populate AI Insights & Anomalies
    for item in extract_business_insights(fin_rows):
        db.add(BusinessInsight(org_id=org.id, dataset_id=fin_ds.id, category=item["category"], severity=item["severity"], title=item["title"], explanation=item["explanation"], evidence_json=item["evidence"]))
    for anom in detect_anomalies(fin_rows, "revenue", "isolation_forest")[:5]:
        db.add(AnomalyRecord(org_id=org.id, dataset_id=fin_ds.id, metric_column="revenue", method="isolation_forest", record_index=anom["record_index"], observed_value=anom["observed_value"], expected_value=anom["expected_value"], anomaly_score=anom["anomaly_score"], severity=anom["severity"], explanation=anom["explanation"], context_json=anom["context"]))

    # 12. Automation Rule & Notification
    db.add(AutomationRule(org_id=org.id, name="High-Severity Anomaly Alert", trigger_type="anomaly_detected", action_type="notify_team", condition_json={"severity": "high"}, action_config_json={"channel": "in_app"}))
    db.add(Notification(org_id=org.id, user_id=admin.id, title="Welcome to ReportGenie", message="Synthetic Financial & Retail datasets are seeded and ready for exploration.", severity="info", category="system", link="/"))
    db.commit()

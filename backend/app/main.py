"""FastAPI application entrypoint assembling all ReportGenie v1 modules."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    advanced_analytics,
    agents_v5,
    ai_ml,
    ai_ops_v7,
    ai_studio,
    ai_v2,
    alerts_v9,
    alerts_v4,
    auth,
    automation,
    business_risk,
    catalog,
    cockpit_v9,
    causal_v7,
    collaboration,
    command_center_v6,
    compliance_v4,
    connector_sdk,
    contracts_v8,
    copilot_v6,
    customer_intel,
    dashboards,
    dashboards_v4,
    data_marketplace_v7,
    datasets,
    datasources,
    decisions_v9,
    developer_v8,
    documents_v6,
    dq_observatory_v8,
    etl,
    experiments_v9,
    federated_v6,
    financial_v6,
    forecasting_v9,
    formulas,
    governance,
    graph_v6,
    iam_v5,
    incidents_v6,
    industry,
    ingestion,
    jobs,
    joins,
    knowledge_v7,
    kpi_intel_v9,
    lakehouse_v6,
    lineage_v3,
    marketplace,
    mlops_v6,
    model_governance_v8,
    monitoring,
    multimodal_v7,
    nl_query,
    nl_sql,
    operations_v3,
    optimization_v9,
    org_intel_v7,
    performance,
    pipelines,
    predictive_v5,
    presence_v4,
    privacy_v8,
    process_mining_v8,
    quality,
    remediation_v5,
    reports,
    research_v7,
    resilience_v8,
    schedules,
    security_governance,
    semantic_v5,
    simulation_v7,
    streaming_v5,
    system,
    templates,
    tenants,
    users,
    warehouse,
    workflows_v7,
    zerotrust_v7,
)
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.metrics import MetricsMiddleware
from app.core.rate_limit import RateLimitMiddleware
from app.db.base import Base
from app.db.seed_data import seed_initial_data
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401

configure_logging("INFO")
logger = get_logger("reportgenie.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.storage_path
    Base.metadata.create_all(bind=engine)
    if settings.SEED_DEMO_DATA:
        db = SessionLocal()
        try:
            seed_initial_data(db)
            logger.info("ReportGenie database initialized and verified.")
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="ReportGenie Enterprise API",
        version=settings.APP_VERSION,
        description="Automated Reporting, Data Integration, ETL, Business Intelligence & Local AI/ML Platform.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(RateLimitMiddleware)
    application.add_middleware(MetricsMiddleware)

    prefix = settings.API_V1_PREFIX
    for router in (
        system.router,
        auth.router,
        users.router,
        datasources.router,
        ingestion.router,
        etl.router,
        datasets.router,
        quality.router,
        reports.router,
        templates.router,
        schedules.router,
        dashboards.router,
        ai_ml.router,
        ai_v2.router,
        nl_query.router,
        industry.router,
        governance.router,
        automation.router,
        warehouse.router,
        pipelines.router,
        catalog.router,
        advanced_analytics.router,
        collaboration.router,
        security_governance.router,
        marketplace.router,
        monitoring.router,
        formulas.router,
        joins.router,
        jobs.router,
        lineage_v3.router,
        tenants.router,
        performance.router,
        connector_sdk.router,
        operations_v3.router,
        ai_studio.router,
        nl_sql.router,
        dashboards_v4.router,
        presence_v4.router,
        alerts_v4.router,
        compliance_v4.router,
        agents_v5.router,
        semantic_v5.router,
        streaming_v5.router,
        iam_v5.router,
        remediation_v5.router,
        predictive_v5.router,
        lakehouse_v6.router,
        copilot_v6.router,
        financial_v6.router,
        graph_v6.router,
        federated_v6.router,
        mlops_v6.router,
        incidents_v6.router,
        documents_v6.router,
        command_center_v6.router,
        research_v7.router,
        knowledge_v7.router,
        causal_v7.router,
        simulation_v7.router,
        multimodal_v7.router,
        data_marketplace_v7.router,
        zerotrust_v7.router,
        workflows_v7.router,
        org_intel_v7.router,
        ai_ops_v7.router,
        contracts_v8.router,
        dq_observatory_v8.router,
        process_mining_v8.router,
        privacy_v8.router,
        model_governance_v8.router,
        resilience_v8.router,
        developer_v8.router,
        forecasting_v9.router,
        experiments_v9.router,
        decisions_v9.router,
        optimization_v9.router,
        kpi_intel_v9.router,
        alerts_v9.router,
        cockpit_v9.router,
        business_risk.router,
        customer_intel.router,
    ):
        application.include_router(router, prefix=prefix)

    @application.get("/health")
    def root_health():
        return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}

    @application.get("/health/ready")
    def readiness_probe():
        from sqlalchemy import text
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            return {"status": "ready", "database": "reachable"}
        finally:
            db.close()

    return application


app = create_app()

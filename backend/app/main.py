"""FastAPI application entrypoint assembling all ReportGenie v1 modules."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import (
    ai_ml,
    auth,
    automation,
    dashboards,
    datasets,
    datasources,
    etl,
    governance,
    industry,
    ingestion,
    nl_query,
    quality,
    reports,
    schedules,
    system,
    templates,
    users,
)
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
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
        nl_query.router,
        industry.router,
        governance.router,
        automation.router,
    ):
        application.include_router(router, prefix=prefix)

    @application.get("/health")
    def root_health():
        return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}

    return application


app = create_app()

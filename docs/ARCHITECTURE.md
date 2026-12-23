# ReportGenie System Architecture

ReportGenie is a modular, multi-tenant enterprise reporting and business intelligence platform built with a Python FastAPI backend, SQLAlchemy 2.0 ORM, Pandas/Scikit-learn data & ML engines, and a React + TypeScript + Vite frontend.

## Layers

1. **Identity & Multi-Tenancy (`app/core/security.py`, `app/api/v1/auth.py`, `app/api/v1/users.py`)**
   - JWT access/refresh tokens signed with HS256.
   - Bcrypt password hashing with random salt.
   - Fernet symmetric encryption for stored connector credentials and MFA secrets.
   - Optional RFC 6238 TOTP Multi-Factor Authentication.
   - 8 enterprise roles (`super_admin`, `org_admin`, `reporting_manager`, `data_analyst`, `report_creator`, `report_reviewer`, `business_manager`, `viewer`) enforced via FastAPI dependencies.
   - Every dataset, data source, report, schedule, dashboard, insight, anomaly, and audit record is scoped by `org_id`.

2. **Connector SDK & Data Integration (`app/connectors/`)**
   - Abstract `BaseConnector` contract with `test_connection()`, `fetch_records()`, `infer_schema()`, and `metadata()`.
   - Dynamic `ConnectorRegistry` enabling plug-and-play custom connectors.
   - 12 built-in adapters: CSV, Excel (pandas + stdlib OOXML fallback), JSON, XML (`defusedxml` XXE-safe), SQLite, PostgreSQL, MySQL, MongoDB, REST API, Webhook, SFTP, and Cloud Storage.

3. **Data Engineering (`ingestion_engine.py`, `etl_engine.py`, `quality_engine.py`)**
   - Full and incremental ingestion with SHA-256 row deduplication, retries, malformed-record quarantine, and immutable dataset versions.
   - 14 composable Pandas/NumPy ETL operations with live preview before committing.
   - Multi-dimension quality profiling (completeness, uniqueness, validity, consistency, freshness) and configurable rule engine including drift detection.

4. **Reporting, Exports & Scheduling (`report_engine.py`, `exporters/`, `scheduler_service.py`)**
   - Visual Report Builder API supporting filters, safe calculated fields, grouping, aggregations, KPIs, and version diffs/restores.
   - 6 real export formats: PDF (ReportLab), Excel (XlsxWriter), CSV, HTML (Jinja2), JSON, and Word (pure OOXML DOCX builder).
   - Timezone-aware recurring schedules with conditional execution, SMTP email, webhook, and in-app notification delivery.

5. **Local AI/ML & Natural Language Reporting (`ai_engine.py`, `nl_query_engine.py`)**
   - Zero paid API keys required.
   - Executive summarization, statistical insight extraction, anomaly detection (Isolation Forest, Local Outlier Factor, Z-score, IQR), Holt-Winters & Ridge time-series forecasting, RandomForest classification with accuracy/F1 evaluation, and report recommendations.
   - Deterministic NL-to-report-query compiler with SQL injection pattern guardrails.

6. **Enterprise Governance & Automation (`governance.py`, `automation.py`)**
   - Approval workflows (`draft` → `in_review` → `published` / `changes_requested`).
   - Event-driven automation rules and immutable audit log trail.

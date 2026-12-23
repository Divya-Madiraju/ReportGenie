# ReportGenie

**Enterprise Automated Reporting, Data Integration, Analytics and Business Intelligence Platform**

ReportGenie automates the complete business reporting lifecycle: multi-source data integration, ingestion and validation, ETL cleaning and transformation, data quality monitoring, visual report design, multi-format automated report generation (PDF, Excel, CSV, HTML, JSON, DOCX), timezone-aware scheduling and distribution, interactive BI dashboards, local AI/ML analytics (executive summarization, insights, anomaly detection, forecasting, predictive analytics, natural-language query), industry-specific reporting packs, enterprise governance/RBAC, and event-driven automation.

## Architecture Overview

- **Backend**: Python 3.14, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL (with zero-config SQLite fallback for local development), Redis (optional cache/broker adapter).
- **Data Engineering**: Pandas, NumPy, PyArrow-compatible schema inference, pluggable Connector SDK (CSV, Excel, JSON, XML, SQLite, PostgreSQL, MySQL, MongoDB, REST API, Webhook, SFTP, Cloud Storage).
- **Reporting & Exports**: Visual Report Builder, ReportLab (PDF), XlsxWriter/OpenPyXL (Excel), Jinja2 (HTML), CSV, JSON, OOXML DOCX generator.
- **Analytics & AI/ML**: Scikit-learn (Isolation Forest, Local Outlier Factor, Ridge/RandomForest/GradientBoosting), SciPy statistical tests, Holt-Winters exponential smoothing forecasting, deterministic NLP report query compiler (no arbitrary SQL execution, no paid LLM API required).
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, TanStack React Query, Recharts, Lucide React.
- **DevOps & QA**: Docker Compose, GitHub Actions CI, Pytest, reproducible LOC and GitHub verification scripts.

## Quick Start

### Backend
```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000
```
API docs are available at `http://localhost:8000/docs`.

Default seeded demo credentials (local development only — change in production via `.env`):
- **Super Admin**: `admin@reportgenie.local` / `Admin@ReportGenie2026`
- **Analyst**: `analyst@reportgenie.local` / `Analyst@ReportGenie2026`
- **Viewer**: `viewer@reportgenie.local` / `Viewer@ReportGenie2026`

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### Docker Compose
```bash
docker compose up --build
```

## Verification Scripts

```bash
python scripts/count_loc.py
python scripts/verify_github.py
```

## Documentation

See [`docs/`](docs/) for architecture, database schema, API reference, connector SDK guide, ETL guide, AI/ML methodology, security model, deployment guide, and verification reports.

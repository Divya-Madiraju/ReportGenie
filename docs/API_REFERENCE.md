# ReportGenie API Reference Summary

Base URL: `/api/v1` (Interactive OpenAPI docs available at `/docs`).

| Domain | Prefix | Key Endpoints |
|---|---|---|
| System | `/system` | `GET /health` |
| Auth | `/auth` | `POST /register`, `POST /login`, `POST /refresh`, `GET /me`, `POST /mfa/setup`, `POST /mfa/verify` |
| Orgs & Users | `/organizations`, `/users`, `/roles` | `GET/PATCH /organizations/current`, `GET/POST /organizations/teams`, `GET/POST/PATCH /users`, `GET /roles` |
| Data Sources | `/datasources` | `GET /catalog`, `GET/POST/PATCH/DELETE`, `POST /{id}/test`, `POST /upload-file` |
| Ingestion | `/ingestion` | `GET/POST /jobs`, `POST /jobs/{id}/run`, `GET /logs`, `GET /logs/{id}/failed-records` |
| ETL | `/etl` | `GET /operations`, `GET/POST /workflows`, `POST /preview`, `POST /workflows/{id}/run` |
| Datasets | `/datasets` | `GET/POST/DELETE`, `POST /upload`, `GET /{id}`, `GET /{id}/records` |
| Data Quality | `/quality` | `GET /datasets/{id}/profile`, `GET/POST /rules`, `POST /datasets/{id}/run`, `GET /results` |
| Reports | `/reports` | `GET/POST/PATCH`, `POST /preview`, `POST /{id}/generate`, `GET /history`, `GET /exports/{id}/download`, `GET /{id}/versions`, `GET /{id}/versions/diff`, `POST /{id}/versions/{v}/restore` |
| Templates | `/templates` | `GET/POST`, `POST /{id}/duplicate` |
| Scheduling | `/schedules` | `GET/POST/DELETE`, `POST /{id}/run`, `POST /{id}/toggle` |
| BI Dashboards | `/dashboards` | `GET /overview`, `GET/POST`, `GET /{id}`, `POST /{id}/widgets`, `DELETE /{id}/widgets/{wid}` |
| AI & ML | `/ai` | `POST /summarize/{ds}`, `POST /insights/{ds}/generate`, `GET /insights`, `POST /anomalies/detect`, `GET /anomalies`, `POST /anomalies/{id}/acknowledge`, `POST /forecast`, `GET /forecasts`, `POST /models/train`, `GET /recommendations/{ds}` |
| NL Query | `/nl-query` | `POST /` |
| Industry Packs | `/industry` | `GET /packs`, `POST /packs/{id}/provision` |
| Governance | `/governance` | `GET/POST /approvals`, `POST /approvals/{id}/decide`, `GET /audit-logs` |
| Automation | `/automation` | `GET/POST /rules`, `POST /rules/{id}/trigger`, `POST /rules/{id}/toggle`, `GET /logs`, `GET /notifications`, `POST /notifications/{id}/read` |

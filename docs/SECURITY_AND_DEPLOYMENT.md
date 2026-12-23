# Security, Privacy & Deployment Guide

## Security Controls

- **Password Storage**: Salted `bcrypt` hashes.
- **Token Security**: Signed JWT access tokens (`120m` default) and refresh tokens (`7d` default).
- **Credential Encryption**: Data source credentials and TOTP MFA secrets are encrypted at rest with Fernet (`cryptography`).
- **XXE Protection**: XML connector uses `defusedxml`.
- **SQL Safety**: Natural-language query compiler never executes raw user/LLM SQL and rejects destructive patterns (`DROP`, `DELETE`, `UNION SELECT`, etc.).
- **Calculated Field Safety**: Report calculated fields execute typed binary arithmetic only — zero `eval()`.
- **Organization Isolation**: Every query filters explicitly by `current_user.org_id`.
- **Rate Limiting**: Sliding-window per-IP rate limiting middleware enabled by default.
- **Audit Logging**: Authentication, connector changes, ETL runs, report exports, approvals, and blocked NL queries are recorded in `audit_logs`.

## Production Deployment

1. Copy environment variables:
   - `DATABASE_URL=postgresql+psycopg://user:pass@postgres:5432/reportgenie`
   - `REDIS_URL=redis://redis:6379/0`
   - `SECRET_KEY=<32+ byte random string>`
   - `ENCRYPTION_KEY=<Fernet key>`
   - `SEED_DEMO_DATA=false`
2. Run Alembic migrations:
   ```bash
   cd backend && alembic upgrade head
   ```
3. Launch with Docker Compose:
   ```bash
   docker compose up -d --build
   ```
4. Configure SMTP settings (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`) for scheduled email delivery.

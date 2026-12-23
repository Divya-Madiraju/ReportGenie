# ReportGenie v3.0 Enterprise Expansion Architecture

ReportGenie v3.0 extends v1.0 + v2.0 (preserving 100% of existing APIs, models, tests, and workspaces) with:

1. **Sandboxed AST Formula & Expression Engine** (`/api/v1/formulas`) — `ast.parse(mode="eval")` whitelist, zero `eval()`, logical/math/aggregation/financial (`MARGIN`, `ROI`, `CAGR`, `NPV`, `PMT`) and date functions (`YEAR`, `MONTH`, `DAYS_BETWEEN`), autocomplete catalog, dependency graph, and DFS circular dependency detection.
2. **Cross-Dataset Visual Join Engine** (`/api/v1/joins`) — Sequential `inner`, `left`, `right`, and `full` outer joins across datasets with schema compatibility validation, query plan hints (`broadcast_right` / `hash_join`), execution previews, and saved join views.
3. **Distributed Job Queue & Worker Pool** (`/api/v1/jobs`) — Priority-ordered queue (`1` highest–`10` lowest), job dependency gates, retries, checkpoints, and worker heartbeat monitoring.
4. **Advanced Lineage & Blast-Radius Impact Analysis** (`/api/v1/lineage-v3`) — BFS upstream/downstream tracing, blast-radius scoring, and immutable historical graph snapshots.
5. **Enterprise Multi-Tenancy & Quotas** (`/api/v1/tenants`) — Subscription tiers (`starter`, `growth`, `enterprise`), quota enforcement metadata, live usage metering, and org-scoped audit rollups.
6. **Performance Engine** (`/api/v1/performance`) — Thread-safe LRU TTL query cache, memory-efficient chunked streaming aggregator, and reproducible vectorized Pandas/NumPy micro-benchmarks.
7. **Connector SDK Kit & Certification** (`/api/v1/connector-sdk`) — Token-bucket rate limiter, pagination iterator, exponential backoff retry, auth header adapters, and automated compliance certification across all 12 registered connectors.
8. **Backups & Collaborative Draft Locking** (`/api/v1/ops-v3`) — SHA-256 verified JSON org metadata snapshots, optimistic report edit locks with conflict prevention, and collaboration activity feed.
9. **Frontend Test Scaffolds** — Vitest unit smoke spec and Playwright E2E spec ready to run once optional test runners are installed.

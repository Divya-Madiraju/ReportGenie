"""Microsoft SQL Server connector adapter (optional pyodbc/pymssql driver)."""

from __future__ import annotations

import time
from typing import Any, Dict, List

from app.connectors.base import BaseConnector, ConnectionTestResult


class MSSQLConnector(BaseConnector):
    source_type = "mssql"
    display_name = "Microsoft SQL Server"
    category = "database"
    description = "Connect to SQL Server or Azure SQL databases (requires optional pyodbc or pymssql driver)."
    config_fields = [
        {"name": "host", "label": "Server Host", "type": "text", "required": True},
        {"name": "port", "label": "Port", "type": "number", "default": 1433},
        {"name": "database", "label": "Database Name", "type": "text", "required": True},
        {"name": "table_name", "label": "Table / View", "type": "text", "required": True},
        {"name": "username", "label": "Username", "type": "text", "required": False},
        {"name": "password", "label": "Password", "type": "password", "required": False},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            import pyodbc  # type: ignore  # noqa: F401
        except ImportError:
            return ConnectionTestResult(
                False,
                "Optional dependency 'pyodbc' is not installed; install pyodbc + ODBC Driver 18 to enable live SQL Server connections.",
            )
        try:
            rows = self.fetch_records(limit=10)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "SQL Server connected.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, f"SQL Server connection failed: {exc}")

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        try:
            import pyodbc  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Optional dependency 'pyodbc' is not installed in this environment.") from exc
        table = str(self.config.get("table_name", "")).strip()
        if not table or not all(ch.isalnum() or ch in {"_", "."} for ch in table):
            raise ValueError("Invalid SQL Server table name.")
        host = self.config.get("host", "localhost")
        port = self.config.get("port", 1433)
        db = self.config.get("database", "master")
        user = self.credentials.get("username") or self.config.get("username", "")
        pwd = self.credentials.get("password") or self.config.get("password", "")
        conn_str = f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={host},{port};DATABASE={db};UID={user};PWD={pwd};Encrypt=yes;TrustServerCertificate=yes;"
        conn = pyodbc.connect(conn_str, timeout=5)
        try:
            top_clause = f"TOP {int(limit)}" if limit else "TOP 5000"
            cur = conn.cursor()
            cur.execute(f"SELECT {top_clause} * FROM {table}")
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
        finally:
            conn.close()

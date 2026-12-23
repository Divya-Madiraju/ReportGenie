"""Secure Natural Language to SQL engine (v4.0).

Generates deterministic, schema-aware read-only SELECT statements over authorized
in-org datasets loaded into an isolated ephemeral SQLite read-only execution context
OR validates user/generated SELECT queries against strict security guardrails.

Security guarantees:
- Only single-statement SELECT queries allowed.
- Blocks DDL/DML (DROP, DELETE, UPDATE, INSERT, ALTER, CREATE, REPLACE, TRUNCATE, ATTACH, PRAGMA, VACUUM).
- Blocks comments (--, /* */) and stacked statements (;).
- Enforces tenant-scoped table allowlist and maximum row limit.
- Zero eval()/exec().
"""

from __future__ import annotations

import re
import sqlite3
import time
from typing import Any, Dict, List, Set

from app.core.exceptions import SafeQueryViolationError

FORBIDDEN_KEYWORDS = {
    "drop", "delete", "update", "insert", "alter", "create", "replace",
    "truncate", "attach", "detach", "pragma", "vacuum", "grant", "revoke",
    "copy", "exec", "execute", "load_extension",
}

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def sanitize_identifier(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name).strip())
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"c_{cleaned}"
    return cleaned.lower()


def validate_readonly_sql(sql: str, allowed_tables: Set[str], max_rows: int = 200) -> str:
    if not sql or not sql.strip():
        raise SafeQueryViolationError("SQL query cannot be empty.")
    stripped = sql.strip().rstrip(";").strip()
    if ";" in stripped:
        raise SafeQueryViolationError("Multiple SQL statements are not allowed.")
    if "--" in stripped or "/*" in stripped or "*/" in stripped:
        raise SafeQueryViolationError("SQL comments are not allowed.")
    if not re.match(r"^(select|with)\b", stripped, flags=re.IGNORECASE):
        raise SafeQueryViolationError("Only read-only SELECT queries are permitted.")

    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", stripped.lower())
    for tok in tokens:
        if tok in FORBIDDEN_KEYWORDS:
            raise SafeQueryViolationError(f"Disallowed SQL keyword detected: '{tok.upper()}'.")

    # Validate referenced tables against allowlist
    referenced = re.findall(r"\b(?:from|join)\s+([A-Za-z_][A-Za-z0-9_]*)", stripped, flags=re.IGNORECASE)
    allowed_low = {t.lower() for t in allowed_tables}
    for tbl in referenced:
        if tbl.lower() not in allowed_low:
            raise SafeQueryViolationError(f"Table '{tbl}' is not in the authorized tenant schema.")

    if not re.search(r"\blimit\s+\d+\b", stripped, flags=re.IGNORECASE):
        stripped = f"{stripped} LIMIT {int(max_rows)}"
    else:
        stripped = re.sub(
            r"\blimit\s+(\d+)\b",
            lambda m: f"LIMIT {min(int(m.group(1)), int(max_rows))}",
            stripped,
            flags=re.IGNORECASE,
        )
    return stripped


def generate_sql_from_nl(question: str, table_name: str, columns: List[Dict[str, str]], max_rows: int = 200) -> Dict[str, str]:
    tbl = sanitize_identifier(table_name)
    col_names = [sanitize_identifier(c["name"]) for c in columns]
    num_cols = [sanitize_identifier(c["name"]) for c in columns if c.get("type") in {"integer", "float"}]
    cat_cols = [sanitize_identifier(c["name"]) for c in columns if sanitize_identifier(c["name"]) not in num_cols]
    q = question.lower()

    metric = next((c for c in num_cols if c in q or c.replace("_", " ") in q), num_cols[0] if num_cols else (col_names[0] if col_names else "*"))
    dim = next((c for c in cat_cols if c in q or c.replace("_", " ") in q), cat_cols[0] if cat_cols else "")

    top_m = re.search(r"\btop\s+(\d+)\b", q)
    lim = min(int(top_m.group(1)), max_rows) if top_m else min(25, max_rows)

    if any(w in q for w in ["count", "how many", "number of"]):
        if dim and any(w in q for w in ["by ", "per ", "each ", "top "]):
            sql = f"SELECT {dim}, COUNT(*) AS record_count FROM {tbl} GROUP BY {dim} ORDER BY record_count DESC LIMIT {lim}"
            exp = f"Counts records grouped by '{dim}', returning the top {lim} groups."
        else:
            sql = f"SELECT COUNT(*) AS record_count FROM {tbl} LIMIT 1"
            exp = f"Counts total records in '{tbl}'."
    elif any(w in q for w in ["average", "avg", "mean"]):
        if dim and any(w in q for w in ["by ", "per ", "each ", "compare"]):
            sql = f"SELECT {dim}, ROUND(AVG({metric}), 2) AS avg_{metric} FROM {tbl} GROUP BY {dim} ORDER BY avg_{metric} DESC LIMIT {lim}"
            exp = f"Computes average '{metric}' grouped by '{dim}'."
        else:
            sql = f"SELECT ROUND(AVG({metric}), 2) AS avg_{metric} FROM {tbl} LIMIT 1"
            exp = f"Computes overall average '{metric}'."
    elif dim and any(w in q for w in ["by ", "per ", "each ", "top ", "compare", "breakdown"]):
        order_dir = "ASC" if any(w in q for w in ["lowest", "worst", "bottom"]) else "DESC"
        sql = f"SELECT {dim}, ROUND(SUM({metric}), 2) AS total_{metric} FROM {tbl} GROUP BY {dim} ORDER BY total_{metric} {order_dir} LIMIT {lim}"
        exp = f"Aggregates SUM({metric}) grouped by '{dim}', ordered {order_dir}, limited to {lim} rows."
    else:
        sel = ", ".join(col_names[:8]) if col_names else "*"
        sql = f"SELECT {sel} FROM {tbl} LIMIT {lim}"
        exp = f"Returns up to {lim} preview rows from '{tbl}'."

    return {"sql": sql, "explanation": exp, "table_name": tbl}


def execute_readonly_on_records(
    table_name: str,
    records: List[Dict[str, Any]],
    sql: str,
    max_rows: int = 200,
    timeout_seconds: float = 5.0,
) -> Dict[str, Any]:
    tbl = sanitize_identifier(table_name)
    safe_sql = validate_readonly_sql(sql, allowed_tables={tbl}, max_rows=max_rows)
    if not records:
        return {"sql": safe_sql, "columns": [], "rows": [], "row_count": 0, "duration_ms": 0}

    col_map = {k: sanitize_identifier(k) for k in records[0].keys()}
    safe_cols = list(dict.fromkeys(col_map.values()))
    t0 = time.perf_counter()

    conn = sqlite3.connect(":memory:")
    # Enforce hard execution deadline via SQLite progress handler
    deadline = time.monotonic() + max(0.5, float(timeout_seconds))

    def _progress_guard() -> int:
        return 1 if time.monotonic() > deadline else 0

    conn.set_progress_handler(_progress_guard, 10000)
    try:
        col_defs = []
        for orig_k, sc in col_map.items():
            sample = next((r.get(orig_k) for r in records[:50] if r.get(orig_k) is not None), None)
            if isinstance(sample, bool):
                ctype = "INTEGER"
            elif isinstance(sample, int):
                ctype = "INTEGER"
            elif isinstance(sample, float):
                ctype = "REAL"
            else:
                ctype = "TEXT"
            col_defs.append(f'"{sc}" {ctype}')
        conn.execute(f'CREATE TABLE "{tbl}" ({", ".join(col_defs)})')
        placeholders = ", ".join("?" for _ in col_map)
        orig_keys = list(col_map.keys())
        conn.executemany(
            f'INSERT INTO "{tbl}" VALUES ({placeholders})',
            [[r.get(k) for k in orig_keys] for r in records],
        )
        cur = conn.execute(safe_sql)
        out_cols = [desc[0] for desc in (cur.description or [])]
        fetched = cur.fetchmany(max_rows)
        rows = [dict(zip(out_cols, row)) for row in fetched]
    finally:
        conn.close()

    dur_ms = int((time.perf_counter() - t0) * 1000)
    return {"sql": safe_sql, "columns": out_cols, "rows": rows, "row_count": len(rows), "duration_ms": dur_ms}

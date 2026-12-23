"""Advanced security policy enforcement: row-level security (RLS) and column-level data masking."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List


def mask_value(value: Any, strategy: str = "partial") -> Any:
    if value is None:
        return None
    s = str(value)
    if strategy == "redact":
        return "[REDACTED]"
    if strategy == "hash":
        return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]
    if strategy == "email" and "@" in s:
        user, domain = s.split("@", 1)
        return f"{user[:2]}***@{domain}"
    if len(s) <= 4:
        return "****"
    return f"{s[:2]}{'*' * min(6, len(s) - 4)}{s[-2:]}"


def apply_rls_and_masking(
    records: List[Dict[str, Any]],
    role: str,
    rls_policies: List[Dict[str, Any]],
    col_permissions: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if role == "super_admin":
        return records

    filtered = list(records)
    for pol in rls_policies:
        if pol.get("role_name") != role or not pol.get("is_enabled", True):
            continue
        col = pol["column_name"]
        op = pol.get("operator", "eq")
        val = str(pol["filter_value"])
        if op == "eq":
            filtered = [r for r in filtered if str(r.get(col, "")) == val]
        elif op == "neq":
            filtered = [r for r in filtered if str(r.get(col, "")) != val]
        elif op == "contains":
            filtered = [r for r in filtered if val.lower() in str(r.get(col, "")).lower()]

    active_col_rules = [cp for cp in col_permissions if cp.get("role_name") == role]
    if not active_col_rules:
        return filtered

    out = []
    for row in filtered:
        new_row = dict(row)
        for rule in active_col_rules:
            col = rule["column_name"]
            if col not in new_row:
                continue
            mode = rule.get("access_mode", "mask")
            if mode == "deny":
                new_row.pop(col, None)
            elif mode == "mask":
                new_row[col] = mask_value(new_row[col], rule.get("mask_strategy", "partial"))
        out.append(new_row)
    return out

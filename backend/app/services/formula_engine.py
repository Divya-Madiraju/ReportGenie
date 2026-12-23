"""Sandboxed AST-based Formula and Expression Evaluation Engine (v3.0).

Zero eval()/exec() usage. Supports arithmetic, comparisons, conditional IF(),
aggregations (SUM, AVG, MIN, MAX, COUNT), math helpers, financial functions
(MARGIN, CAGR, NPV, PMT, ROI), date utilities (YEAR, MONTH, DAYS_BETWEEN),
syntax validation, dependency extraction, and circular dependency detection.
"""

from __future__ import annotations

import ast
import math
from datetime import date, datetime
from typing import Any, Callable, Dict, List, Set

FUNCTION_CATALOG: List[Dict[str, str]] = [
    {"name": "IF", "signature": "IF(cond, then_val, else_val)", "category": "logical", "description": "Conditional branching expression."},
    {"name": "COALESCE", "signature": "COALESCE(a, b, ...)", "category": "logical", "description": "Return first non-null value."},
    {"name": "ABS", "signature": "ABS(x)", "category": "math", "description": "Absolute value."},
    {"name": "ROUND", "signature": "ROUND(x, digits)", "category": "math", "description": "Round number to given precision."},
    {"name": "SQRT", "signature": "SQRT(x)", "category": "math", "description": "Square root for non-negative values."},
    {"name": "LOG", "signature": "LOG(x)", "category": "math", "description": "Natural logarithm for positive values."},
    {"name": "SUM", "signature": "SUM(a, b, ...)", "category": "aggregation", "description": "Sum of arguments or column series."},
    {"name": "AVG", "signature": "AVG(a, b, ...)", "category": "aggregation", "description": "Arithmetic mean."},
    {"name": "MIN", "signature": "MIN(a, b, ...)", "category": "aggregation", "description": "Minimum value."},
    {"name": "MAX", "signature": "MAX(a, b, ...)", "category": "aggregation", "description": "Maximum value."},
    {"name": "COUNT", "signature": "COUNT(a, b, ...)", "category": "aggregation", "description": "Count non-null values."},
    {"name": "MARGIN", "signature": "MARGIN(revenue, cost)", "category": "financial", "description": "Profit margin percentage: (rev - cost) / rev * 100."},
    {"name": "ROI", "signature": "ROI(gain, cost)", "category": "financial", "description": "Return on investment percentage."},
    {"name": "CAGR", "signature": "CAGR(start, end, years)", "category": "financial", "description": "Compound annual growth rate percentage."},
    {"name": "NPV", "signature": "NPV(rate, cf1, cf2, ...)", "category": "financial", "description": "Net present value of future cash flows."},
    {"name": "PMT", "signature": "PMT(rate, nper, pv)", "category": "financial", "description": "Periodic loan payment amount."},
    {"name": "YEAR", "signature": "YEAR(date_str)", "category": "datetime", "description": "Extract 4-digit year from ISO date string."},
    {"name": "MONTH", "signature": "MONTH(date_str)", "category": "datetime", "description": "Extract month (1-12) from ISO date string."},
    {"name": "DAYS_BETWEEN", "signature": "DAYS_BETWEEN(d1, d2)", "category": "datetime", "description": "Absolute difference in days between two ISO dates."},
]


def _parse_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return datetime.fromisoformat(str(val).replace("Z", "+00:00")).date()


def _flatten_nums(args: tuple[Any, ...]) -> List[float]:
    out: List[float] = []
    for a in args:
        if isinstance(a, (list, tuple)):
            for x in a:
                if x is not None:
                    out.append(float(x))
        elif a is not None:
            out.append(float(a))
    return out


def _safe_margin(rev: Any, cost: Any) -> float:
    r = float(rev or 0)
    return round(((r - float(cost or 0)) / r) * 100.0, 2) if r != 0 else 0.0


def _safe_roi(gain: Any, cost: Any) -> float:
    c = float(cost or 0)
    return round(((float(gain or 0) - c) / c) * 100.0, 2) if c != 0 else 0.0


def _safe_cagr(start: Any, end: Any, years: Any) -> float:
    s, e, y = float(start or 0), float(end or 0), float(years or 1)
    if s <= 0 or e <= 0 or y <= 0:
        return 0.0
    return round(((e / s) ** (1.0 / y) - 1.0) * 100.0, 2)


def _safe_npv(rate: Any, *cashflows: Any) -> float:
    r = float(rate)
    cfs = _flatten_nums(cashflows)
    return round(sum(cf / ((1.0 + r) ** (i + 1)) for i, cf in enumerate(cfs)), 2)


def _safe_pmt(rate: Any, nper: Any, pv: Any) -> float:
    r, n, p = float(rate), float(nper), float(pv)
    if n <= 0:
        return 0.0
    if r == 0:
        return round(-p / n, 2)
    return round(-(p * r * (1.0 + r) ** n) / (((1.0 + r) ** n) - 1.0), 2)


SAFE_FUNCTIONS: Dict[str, Callable[..., Any]] = {
    "IF": lambda c, a, b: a if c else b,
    "COALESCE": lambda *args: next((x for x in args if x is not None and x != ""), None),
    "ABS": lambda x: abs(float(x or 0)),
    "ROUND": lambda x, d=2: round(float(x or 0), int(d)),
    "SQRT": lambda x: math.sqrt(max(0.0, float(x or 0))),
    "LOG": lambda x: math.log(float(x)) if float(x or 0) > 0 else 0.0,
    "SUM": lambda *args: round(sum(_flatten_nums(args)), 4),
    "AVG": lambda *args: round(sum(_flatten_nums(args)) / max(1, len(_flatten_nums(args))), 4),
    "MIN": lambda *args: min(_flatten_nums(args)) if _flatten_nums(args) else 0.0,
    "MAX": lambda *args: max(_flatten_nums(args)) if _flatten_nums(args) else 0.0,
    "COUNT": lambda *args: sum(1 for x in args if x is not None and x != ""),
    "MARGIN": _safe_margin,
    "ROI": _safe_roi,
    "CAGR": _safe_cagr,
    "NPV": _safe_npv,
    "PMT": _safe_pmt,
    "YEAR": lambda d: _parse_date(d).year,
    "MONTH": lambda d: _parse_date(d).month,
    "DAYS_BETWEEN": lambda d1, d2: abs((_parse_date(d2) - _parse_date(d1)).days),
}

_ALLOWED_NODES = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call,
    ast.Name, ast.Load, ast.Constant,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
    ast.UAdd, ast.USub, ast.Not, ast.And, ast.Or,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
)


def parse_and_validate(expression: str) -> Dict[str, Any]:
    if not expression or not expression.strip():
        return {"valid": False, "error": "Formula expression cannot be empty.", "dependencies": [], "functions_used": []}
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as exc:
        return {"valid": False, "error": f"Syntax error: {exc.msg}", "dependencies": [], "functions_used": []}

    deps: Set[str] = set()
    funcs: Set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            return {"valid": False, "error": f"Disallowed syntax element: {type(node).__name__}", "dependencies": [], "functions_used": []}
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id.upper() not in SAFE_FUNCTIONS:
                fname = node.func.id if isinstance(node.func, ast.Name) else "<expr>"
                return {"valid": False, "error": f"Unsupported function '{fname}'.", "dependencies": [], "functions_used": []}
            funcs.add(node.func.id.upper())
        elif isinstance(node, ast.Name):
            if node.id.upper() not in SAFE_FUNCTIONS:
                deps.add(node.id)
    return {
        "valid": True,
        "error": "",
        "dependencies": sorted(deps),
        "functions_used": sorted(funcs),
        "ast_depth": _ast_depth(tree),
    }


def _ast_depth(node: ast.AST) -> int:
    children = list(ast.iter_child_nodes(node))
    return 1 + max((_ast_depth(c) for c in children), default=0)


def _eval_node(node: ast.AST, context: Dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, context)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return context.get(node.id, 0)
    if isinstance(node, ast.UnaryOp):
        v = _eval_node(node.operand, context)
        if isinstance(node.op, ast.UAdd):
            return +float(v)
        if isinstance(node.op, ast.USub):
            return -float(v)
        if isinstance(node.op, ast.Not):
            return not bool(v)
    if isinstance(node, ast.BinOp):
        l = _eval_node(node.left, context)
        r = _eval_node(node.right, context)
        if isinstance(node.op, ast.Add):
            return float(l or 0) + float(r or 0)
        if isinstance(node.op, ast.Sub):
            return float(l or 0) - float(r or 0)
        if isinstance(node.op, ast.Mult):
            return float(l or 0) * float(r or 0)
        if isinstance(node.op, ast.Div):
            return float(l or 0) / float(r) if float(r or 0) != 0 else 0.0
        if isinstance(node.op, ast.FloorDiv):
            return float(l or 0) // float(r) if float(r or 0) != 0 else 0.0
        if isinstance(node.op, ast.Mod):
            return float(l or 0) % float(r) if float(r or 0) != 0 else 0.0
        if isinstance(node.op, ast.Pow):
            exp = min(20.0, max(-20.0, float(r or 0)))
            return float(l or 0) ** exp
    if isinstance(node, ast.BoolOp):
        vals = [_eval_node(v, context) for v in node.values]
        return all(vals) if isinstance(node.op, ast.And) else any(vals)
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, context)
        for op, comp in zip(node.ops, node.comparators):
            right = _eval_node(comp, context)
            ok = (
                (left == right) if isinstance(op, ast.Eq) else
                (left != right) if isinstance(op, ast.NotEq) else
                (float(left or 0) < float(right or 0)) if isinstance(op, ast.Lt) else
                (float(left or 0) <= float(right or 0)) if isinstance(op, ast.LtE) else
                (float(left or 0) > float(right or 0)) if isinstance(op, ast.Gt) else
                (float(left or 0) >= float(right or 0))
            )
            if not ok:
                return False
            left = right
        return True
    if isinstance(node, ast.Call):
        fn_name = node.func.id.upper()  # type: ignore[attr-defined]
        args = [_eval_node(a, context) for a in node.args]
        return SAFE_FUNCTIONS[fn_name](*args)
    raise ValueError(f"Unsupported AST node: {type(node).__name__}")


def evaluate_expression(expression: str, context: Dict[str, Any]) -> Any:
    check = parse_and_validate(expression)
    if not check["valid"]:
        raise ValueError(check["error"])
    tree = ast.parse(expression.strip(), mode="eval")
    return _eval_node(tree, context)


def detect_circular_dependencies(formulas: Dict[str, List[str]]) -> List[str]:
    """Return list of all formula names involved in any dependency cycle using DFS stack slicing."""
    color: Dict[str, int] = {k: 0 for k in formulas}  # 0=unvisited, 1=visiting, 2=done
    in_cycle: Set[str] = set()
    stack: List[str] = []

    def dfs(u: str) -> None:
        color[u] = 1
        stack.append(u)
        for dep in formulas.get(u, []):
            if dep not in color:
                continue
            if color[dep] == 1:
                idx = stack.index(dep)
                in_cycle.update(stack[idx:])
            elif color[dep] == 0:
                dfs(dep)
        stack.pop()
        color[u] = 2

    for name in formulas:
        if color[name] == 0:
            dfs(name)
    return sorted(in_cycle)

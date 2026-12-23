"""Reproducible first-party LOC measurement utility for ReportGenie.

Excludes third-party dependencies, virtual environments, build outputs,
lockfiles, binary assets, empty lines, and optional comment-only lines.
Outputs language-wise and module-wise breakdowns plus JSON output.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

EXCLUDE_DIRS: Set[str] = {
    ".git",
    ".github",
    ".pytest_cache",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "htmlcov",
    "storage",
    ".vite",
    "coverage",
}

EXCLUDE_FILES: Set[str] = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    ".DS_Store",
}

EXT_TO_LANG: Dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (JSX)",
    ".js": "JavaScript",
    ".jsx": "JavaScript (JSX)",
    ".css": "CSS",
    ".html": "HTML",
    ".sql": "SQL",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".toml": "TOML",
    ".json": "JSON",
    ".md": "Markdown",
    ".sh": "Shell",
    ".mako": "Mako Template",
}

SINGLE_LINE_COMMENTS: Dict[str, Tuple[str, ...]] = {
    "Python": ("#",),
    "TypeScript": ("//",),
    "TypeScript (JSX)": ("//",),
    "JavaScript": ("//",),
    "JavaScript (JSX)": ("//",),
    "CSS": (),
    "HTML": (),
    "SQL": ("--",),
    "YAML": ("#",),
    "TOML": ("#",),
    "Shell": ("#",),
}


def classify_module(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    if norm.startswith("backend/tests/"):
        return "Tests (Backend)"
    if norm.startswith("frontend/src/__tests__/") or ".test." in norm or ".spec." in norm:
        return "Tests (Frontend)"
    if norm.startswith("backend/app/connectors/"):
        return "Data Connectors"
    if norm.startswith("backend/app/services/ingestion") or norm.startswith("backend/app/services/etl") or norm.startswith("backend/app/services/quality"):
        return "Data Engineering"
    if norm.startswith("backend/app/services/report") or norm.startswith("backend/app/services/exporters") or norm.startswith("backend/app/templates"):
        return "Reporting Engine"
    if norm.startswith("backend/app/services/ai_") or norm.startswith("backend/app/services/nl_query") or norm.startswith("backend/app/services/bi_"):
        return "Analytics & ML"
    if norm.startswith("backend/app/"):
        return "Backend Core"
    if norm.startswith("backend/alembic/"):
        return "Database Migrations"
    if norm.startswith("frontend/"):
        return "Frontend"
    if norm.startswith("scripts/"):
        return "Tooling & Scripts"
    if norm.startswith("docs/"):
        return "Documentation"
    return "Configuration"


def count_file(path: Path, lang: str) -> Tuple[int, int, int, int]:
    """Return (total_lines, blank_lines, comment_lines, code_lines)."""
    total = blank = comment = code = 0
    in_block = False
    prefixes = SINGLE_LINE_COMMENTS.get(lang, ())
    text = path.read_text(encoding="utf-8", errors="replace")
    for raw in text.splitlines():
        total += 1
        stripped = raw.strip()
        if not stripped:
            blank += 1
            continue
        if in_block:
            comment += 1
            if "*/" in stripped or "-->" in stripped:
                in_block = False
            continue
        if lang in {"TypeScript", "TypeScript (JSX)", "JavaScript", "JavaScript (JSX)", "CSS"} and stripped.startswith("/*"):
            comment += 1
            if "*/" not in stripped:
                in_block = True
            continue
        if lang == "HTML" and stripped.startswith("<!--"):
            comment += 1
            if "-->" not in stripped:
                in_block = True
            continue
        if prefixes and stripped.startswith(prefixes):
            comment += 1
            continue
        code += 1
    return total, blank, comment, code


def scan_repo(root: Path) -> Dict:
    by_lang: Dict[str, Dict[str, int]] = defaultdict(lambda: {"files": 0, "total": 0, "blank": 0, "comment": 0, "code": 0})
    by_module: Dict[str, Dict[str, int]] = defaultdict(lambda: {"files": 0, "total": 0, "blank": 0, "comment": 0, "code": 0})
    seen_hashes: Dict[str, str] = {}
    duplicates: List[Dict[str, str]] = []
    source_code_total = 0
    all_code_total = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in EXCLUDE_DIRS]
        for fname in sorted(filenames):
            if fname in EXCLUDE_FILES or fname.endswith(".min.js") or fname.endswith(".min.css"):
                continue
            fpath = Path(dirpath) / fname
            ext = fpath.suffix.lower()
            if ext not in EXT_TO_LANG:
                if fname == "Dockerfile":
                    lang = "Dockerfile"
                else:
                    continue
            else:
                lang = EXT_TO_LANG[ext]

            rel = str(fpath.relative_to(root)).replace("\\", "/")
            digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
            if digest in seen_hashes and fpath.stat().st_size > 200:
                duplicates.append({"file": rel, "duplicate_of": seen_hashes[digest]})
            else:
                seen_hashes[digest] = rel

            t, b, c, k = count_file(fpath, lang)
            mod = classify_module(rel)
            for bucket in (by_lang[lang], by_module[mod]):
                bucket["files"] += 1
                bucket["total"] += t
                bucket["blank"] += b
                bucket["comment"] += c
                bucket["code"] += k

            all_code_total += k
            if lang not in {"Markdown", "JSON", "YAML", "TOML"}:
                source_code_total += k

    return {
        "root": str(root),
        "source_code_loc": source_code_total,
        "all_tracked_loc_including_docs_config": all_code_total,
        "duplicate_files_detected": duplicates,
        "by_language": dict(sorted(by_lang.items(), key=lambda x: x[1]["code"], reverse=True)),
        "by_module": dict(sorted(by_module.items(), key=lambda x: x[1]["code"], reverse=True)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure ReportGenie first-party LOC.")
    parser.add_argument("--root", default=".", help="Repository root path")
    parser.add_argument("--json-out", default="", help="Optional path to write JSON summary")
    args = parser.parse_args()

    result = scan_repo(Path(args.root).resolve())
    print("=== ReportGenie Reproducible LOC Report ===")
    print(f"First-party source code LOC (excl. docs/config/data): {result['source_code_loc']:,}")
    print(f"Total LOC (incl. Markdown/JSON/YAML/TOML):            {result['all_tracked_loc_including_docs_config']:,}")
    print(f"Duplicate files (>200B):                              {len(result['duplicate_files_detected'])}")
    print("\n--- By Language ---")
    print(f"{'Language':<22} {'Files':>6} {'Blank':>8} {'Comment':>9} {'Code':>9}")
    for lang, stats in result["by_language"].items():
        print(f"{lang:<22} {stats['files']:>6} {stats['blank']:>8,} {stats['comment']:>9,} {stats['code']:>9,}")
    print("\n--- By Module ---")
    print(f"{'Module':<24} {'Files':>6} {'Code':>9}")
    for mod, stats in result["by_module"].items():
        print(f"{mod:<24} {stats['files']:>6} {stats['code']:>9,}")

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"\nSaved JSON report to {out_path}")


if __name__ == "__main__":
    main()

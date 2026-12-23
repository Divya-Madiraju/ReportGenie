"""Verify real Git commit count and GitHub Pull Request statistics."""

from __future__ import annotations

import json
import subprocess
from typing import Any, Dict


def run_cmd(args: list[str]) -> str:
    proc = subprocess.run(args, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def main() -> None:
    commit_count = run_cmd(["git", "rev-list", "--count", "HEAD"])
    branch = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    remote = run_cmd(["git", "remote", "get-url", "origin"])
    prs_raw = run_cmd(["gh", "pr", "list", "--state", "all", "--limit", "500", "--json", "number,title,state,mergedAt"])
    prs = json.loads(prs_raw) if prs_raw else []
    merged = [p for p in prs if p.get("mergedAt")]
    open_prs = [p for p in prs if p.get("state") == "OPEN"]

    summary: Dict[str, Any] = {
        "repository": remote,
        "branch": branch,
        "total_commits": int(commit_count) if commit_count.isdigit() else 0,
        "total_pull_requests": len(prs),
        "merged_pull_requests": len(merged),
        "open_pull_requests": len(open_prs),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

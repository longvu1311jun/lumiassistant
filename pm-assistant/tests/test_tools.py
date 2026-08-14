"""Kiểm thử tối thiểu (mục 14): allowlist, dữ liệu demo, phát hiện mâu thuẫn.

Chạy:  python -m pytest -q   (hoặc: python tests/test_tools.py)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmassistant.config import load_config  # noqa: E402
from pmassistant.tools import github, jira, local_files  # noqa: E402
from pmassistant.tools.fallback import _delivery_conflicts, local_sprint_report  # noqa: E402
from pmassistant.tools.local_files import AccessDenied  # noqa: E402

PID = "crm-saas"


def _project():
    return load_config().get_project(PID)


def test_demo_sprint_counts():
    issues = jira.get_sprint_issues(_project())["issues"]
    assert len(issues) == 8
    done = [i for i in issues if i["status"] == "Done"]
    assert len(done) == 3  # CRM-140, 141, 142


def test_overdue_detects_crm162():
    overdue = jira.get_overdue_issues(_project())["issues"]
    keys = {i["key"] for i in overdue}
    assert "CRM-162" in keys  # due 08-09 < today 08-13


def test_conflict_crm142_done_but_pr_open_ci_fail():
    conflicts = _delivery_conflicts(_project())
    joined = " ".join(conflicts)
    assert "CRM-142" in joined
    assert "CI" in joined or "merge" in joined


def test_pr87_ci_failed():
    pr = github.get_pull_request_status(_project(), 87)
    assert pr["merged"] is False
    assert pr["ci"] == "failed"


def test_allowlist_blocks_path_traversal():
    cfg = load_config()
    try:
        local_files.read_project_file(cfg, _project(), "../../etc/passwd")
    except AccessDenied:
        return
    raise AssertionError("Path traversal phải bị chặn")


def test_local_report_runs():
    report = local_sprint_report(PID, conversation_id="t", user_id="t")
    assert "Sprint CRM 08" in report
    assert "CRM-142" in report


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)

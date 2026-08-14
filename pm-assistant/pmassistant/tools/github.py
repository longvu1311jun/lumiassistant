"""GitHub read tools (mục 6.4).

Project mode=demo hoặc thiếu GITHUB_TOKEN -> dùng mock_data.
Chỉ dùng scope đọc. Không có tool ghi ở giai đoạn này.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import httpx

from ..config import Project
from . import mock_data

API = "https://api.github.com"


def _client() -> httpx.Client:
    token = os.getenv("GITHUB_TOKEN", "").strip()
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(base_url=API, headers=headers, timeout=20)


def _use_mock(project: Project) -> bool:
    return project.is_demo or not os.getenv("GITHUB_TOKEN", "").strip()


def get_repository_summary(project: Project) -> dict:
    if _use_mock(project):
        return {**mock_data.REPO_SUMMARY, "_source": "demo"}
    with _client() as c:
        r = c.get(f"/repos/{project.github_repo}")
        r.raise_for_status()
        d = r.json()
        return {
            "full_name": d["full_name"],
            "default_branch": d["default_branch"],
            "open_issues": d.get("open_issues_count"),
            "description": d.get("description"),
            "pushed_at": d.get("pushed_at"),
            "_source": "github",
        }


def get_recent_commits(project: Project, since_days: int = 3) -> dict:
    if _use_mock(project):
        return {"since_days": since_days, "commits": mock_data.RECENT_COMMITS, "_source": "demo"}
    since = (datetime.now(timezone.utc) - timedelta(days=since_days)).isoformat()
    with _client() as c:
        r = c.get(f"/repos/{project.github_repo}/commits", params={"since": since, "per_page": 30})
        r.raise_for_status()
        commits = [
            {
                "sha": x["sha"][:7],
                "message": x["commit"]["message"].splitlines()[0],
                "author": x["commit"]["author"]["name"],
                "date": x["commit"]["author"]["date"],
            }
            for x in r.json()
        ]
    return {"since_days": since_days, "commits": commits, "_source": "github"}


def get_open_pull_requests(project: Project) -> dict:
    if _use_mock(project):
        prs = [p for p in mock_data.PULL_REQUESTS if p["state"] == "open"]
        return {"count": len(prs), "pull_requests": prs, "_source": "demo"}
    with _client() as c:
        r = c.get(f"/repos/{project.github_repo}/pulls", params={"state": "open", "per_page": 50})
        r.raise_for_status()
        prs = [
            {
                "number": x["number"], "title": x["title"], "state": "open",
                "branch": x["head"]["ref"], "base": x["base"]["ref"],
                "author": x["user"]["login"], "updated_at": x["updated_at"],
            }
            for x in r.json()
        ]
    return {"count": len(prs), "pull_requests": prs, "_source": "github"}


def get_pull_request_status(project: Project, pr_number: int) -> dict:
    if _use_mock(project):
        for p in mock_data.PULL_REQUESTS:
            if p["number"] == pr_number:
                return {**p, "_source": "demo"}
        return {"error": f"PR #{pr_number} không tồn tại trong demo.", "_source": "demo"}
    with _client() as c:
        r = c.get(f"/repos/{project.github_repo}/pulls/{pr_number}")
        r.raise_for_status()
        d = r.json()
        sha = d["head"]["sha"]
        checks = c.get(f"/repos/{project.github_repo}/commits/{sha}/check-runs")
        ci = "unknown"
        if checks.status_code == 200:
            runs = checks.json().get("check_runs", [])
            if runs:
                ci = "passed" if all(x["conclusion"] == "success" for x in runs) else "failed"
    return {
        "number": d["number"], "title": d["title"],
        "state": "merged" if d.get("merged") else d["state"],
        "merged": bool(d.get("merged")), "branch": d["head"]["ref"], "base": d["base"]["ref"],
        "author": d["user"]["login"], "ci": ci, "updated_at": d["updated_at"],
        "_source": "github",
    }


def get_failed_checks(project: Project) -> dict:
    if _use_mock(project):
        return {"count": len(mock_data.FAILED_CHECKS), "failed": mock_data.FAILED_CHECKS, "_source": "demo"}
    # Với repo thật: duyệt PR mở, tổng hợp check thất bại.
    failed: list[dict] = []
    open_prs = get_open_pull_requests(project)["pull_requests"]
    with _client() as c:
        for pr in open_prs:
            r = c.get(f"/repos/{project.github_repo}/pulls/{pr['number']}")
            if r.status_code != 200:
                continue
            sha = r.json()["head"]["sha"]
            checks = c.get(f"/repos/{project.github_repo}/commits/{sha}/check-runs")
            if checks.status_code != 200:
                continue
            for run in checks.json().get("check_runs", []):
                if run.get("conclusion") not in (None, "success", "neutral", "skipped"):
                    failed.append({
                        "pr": pr["number"], "workflow": run.get("name"),
                        "status": run.get("conclusion"), "detail": run.get("output", {}).get("title"),
                    })
    return {"count": len(failed), "failed": failed, "_source": "github"}

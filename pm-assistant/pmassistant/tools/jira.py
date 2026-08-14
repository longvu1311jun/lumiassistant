"""Jira read tools (mục 6.5) qua REST API v3.

Project mode=demo hoặc thiếu cấu hình Jira -> dùng mock_data.
Chỉ đọc; tool ghi (create/comment) đi qua confirmation gate ở tầng khác.
"""
from __future__ import annotations

import os
from datetime import date

import httpx

from ..config import Project
from . import mock_data


def _jira_ready() -> bool:
    return bool(
        os.getenv("JIRA_BASE_URL", "").strip()
        and os.getenv("JIRA_EMAIL", "").strip()
        and os.getenv("JIRA_API_TOKEN", "").strip()
    )


def _use_mock(project: Project) -> bool:
    return project.is_demo or not _jira_ready()


def _client() -> httpx.Client:
    base = os.getenv("JIRA_BASE_URL", "").rstrip("/")
    auth = (os.getenv("JIRA_EMAIL", ""), os.getenv("JIRA_API_TOKEN", ""))
    return httpx.Client(base_url=f"{base}/rest/api/3", auth=auth,
                        headers={"Accept": "application/json"}, timeout=20)


def _fields(issue: dict) -> dict:
    f = issue.get("fields", {})
    assignee = f.get("assignee")
    return {
        "key": issue["key"],
        "summary": f.get("summary"),
        "status": (f.get("status") or {}).get("name"),
        "assignee": assignee.get("displayName") if assignee else None,
        "due": f.get("duedate"),
        "labels": f.get("labels", []),
        "story_points": f.get("customfield_10016"),
    }


# ---- MVP read tools ----

def get_active_sprint(project: Project) -> dict:
    if _use_mock(project):
        return {**mock_data.ACTIVE_SPRINT, "_source": "demo"}
    # Với Jira thật cần Agile API + board id; để giai đoạn live hoàn thiện.
    return {"error": "Cấu hình board Jira (Agile API) chưa được thiết lập cho project live.",
            "_source": "jira"}


def get_sprint_issues(project: Project) -> dict:
    if _use_mock(project):
        return {"count": len(mock_data.ISSUES), "issues": mock_data.ISSUES, "_source": "demo"}
    jql = f'project = "{project.jira_project_key}" AND sprint in openSprints() ORDER BY status'
    return search_issues(project, jql)


def get_issue(project: Project, issue_key: str) -> dict:
    if _use_mock(project):
        for it in mock_data.ISSUES:
            if it["key"].upper() == issue_key.upper():
                return {**it, "_source": "demo"}
        return {"error": f"Issue {issue_key} không có trong demo.", "_source": "demo"}
    with _client() as c:
        r = c.get(f"/issue/{issue_key}")
        r.raise_for_status()
        return {**_fields(r.json()), "_source": "jira"}


def search_issues(project: Project, jql: str, max_results: int = 50) -> dict:
    if _use_mock(project):
        # Hỗ trợ vài JQL đơn giản trên tập demo.
        return {"jql": jql, "count": len(mock_data.ISSUES),
                "issues": [_ for _ in mock_data.ISSUES], "_source": "demo"}
    with _client() as c:
        r = c.get("/search", params={"jql": jql, "maxResults": max_results,
                                     "fields": "summary,status,assignee,duedate,labels,customfield_10016"})
        r.raise_for_status()
        issues = [_fields(i) for i in r.json().get("issues", [])]
    return {"jql": jql, "count": len(issues), "issues": issues, "_source": "jira"}


def get_blocked_issues(project: Project) -> dict:
    if _use_mock(project):
        blocked = [i for i in mock_data.ISSUES if i.get("blocked_by")]
        return {"count": len(blocked), "issues": blocked, "_source": "demo"}
    jql = (f'project = "{project.jira_project_key}" AND sprint in openSprints() '
           f'AND (status = Blocked OR issueLinkType = "is blocked by") ORDER BY priority')
    return search_issues(project, jql)


def get_overdue_issues(project: Project) -> dict:
    today = mock_data.TODAY if _use_mock(project) else date.today().isoformat()
    if _use_mock(project):
        overdue = [
            i for i in mock_data.ISSUES
            if i.get("due") and i["due"] < today and i["status"] != "Done"
        ]
        return {"as_of": today, "count": len(overdue), "issues": overdue, "_source": "demo"}
    jql = (f'project = "{project.jira_project_key}" AND sprint in openSprints() '
           f'AND duedate < now() AND statusCategory != Done ORDER BY duedate')
    return search_issues(project, jql)


def get_unassigned_issues(project: Project) -> dict:
    if _use_mock(project):
        un = [i for i in mock_data.ISSUES if not i.get("assignee") and i["status"] != "Done"]
        return {"count": len(un), "issues": un, "_source": "demo"}
    jql = (f'project = "{project.jira_project_key}" AND sprint in openSprints() '
           f'AND assignee is EMPTY AND statusCategory != Done')
    return search_issues(project, jql)


def get_workload_by_assignee(project: Project) -> dict:
    issues = get_sprint_issues(project)["issues"]
    load: dict[str, dict] = {}
    for i in issues:
        who = i.get("assignee") or "(chưa gán)"
        b = load.setdefault(who, {"in_progress": 0, "todo": 0, "done": 0, "points": 0})
        status = (i.get("status") or "").lower()
        if status == "done":
            b["done"] += 1
        elif "progress" in status:
            b["in_progress"] += 1
        else:
            b["todo"] += 1
        b["points"] += i.get("story_points") or 0
    return {"by_assignee": load, "_source": "demo" if _use_mock(project) else "jira"}

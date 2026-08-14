"""Báo cáo sprint cục bộ, không cần LLM (mục 7, 8.1).

Dùng để: (a) chạy thử khi chưa có API key, (b) làm "ground truth" cho bộ đánh
giá ở mục 15 — logic xác định tiến độ tách khỏi mô hình ngôn ngữ.
"""
from __future__ import annotations

from ..config import load_config
from . import github, jira


def _delivery_conflicts(project) -> list[str]:
    """Phát hiện Jira/GitHub không đồng bộ theo Definition of Done."""
    policy = project.done_policy
    issues = {i["key"]: i for i in jira.get_sprint_issues(project)["issues"]}
    prs = {p["number"]: p for p in
           github.get_open_pull_requests(project)["pull_requests"]
           + [p for p in _all_prs(project)]}
    conflicts: list[str] = []
    for key, issue in issues.items():
        if (issue.get("status") or "") != policy.jira_status:
            continue
        pr_num = issue.get("pr")
        pr = prs.get(pr_num) if pr_num else None
        if policy.require_pr_merged and (not pr or not pr.get("merged")):
            state = pr.get("state") if pr else "không có PR"
            conflicts.append(
                f"{key} ở trạng thái {policy.jira_status} trên Jira nhưng PR "
                f"#{pr_num or '?'} chưa merge (state: {state})."
            )
        if policy.require_ci_pass and pr and pr.get("ci") == "failed":
            conflicts.append(f"{key}: CI của PR #{pr_num} đang FAIL.")
        if issue.get("acceptance_met") is False:
            conflicts.append(f"{key}: acceptance criteria chưa được xác nhận đầy đủ.")
    return conflicts


def _all_prs(project):
    # gom cả PR đã merge để đối chiếu (demo có sẵn; live cần API riêng).
    if project.is_demo:
        from . import mock_data
        return mock_data.PULL_REQUESTS
    return github.get_open_pull_requests(project)["pull_requests"]


def local_sprint_report(project_id: str, *, conversation_id: str, user_id: str) -> str:
    cfg = load_config()
    project = cfg.get_project(project_id)

    sprint = jira.get_active_sprint(project)
    issues = jira.get_sprint_issues(project)["issues"]
    overdue = jira.get_overdue_issues(project)["issues"]
    blocked = jira.get_blocked_issues(project)["issues"]
    unassigned = jira.get_unassigned_issues(project)["issues"]

    done = [i for i in issues if (i.get("status") or "") == "Done"]
    in_prog = [i for i in issues if "progress" in (i.get("status") or "").lower()]
    todo = [i for i in issues if i not in done and i not in in_prog]
    at_risk = {i["key"] for i in overdue} | {i["key"] for i in blocked}

    conflicts = _delivery_conflicts(project)

    lines: list[str] = []
    lines.append(f"## {sprint.get('name', 'Sprint hiện tại')}")
    if sprint.get("goal"):
        lines.append(f"**Mục tiêu:** {sprint['goal']}")
    lines.append("")
    lines.append(f"- Tổng: {len(issues)} issue")
    lines.append(f"- Hoàn thành: {len(done)}/{len(issues)}")
    lines.append(f"- Đang thực hiện: {len(in_prog)}/{len(issues)}")
    lines.append(f"- Chưa bắt đầu: {len(todo)}/{len(issues)}")
    lines.append(f"- Có nguy cơ (quá hạn/blocked): {len(at_risk)}")

    if overdue:
        lines.append("\n### Quá hạn")
        for i in overdue:
            lines.append(f"- {i['key']} — {i['summary']} — due {i.get('due')} — "
                         f"{i.get('assignee') or 'chưa gán'}")
    if blocked:
        lines.append("\n### Bị block")
        for i in blocked:
            lines.append(f"- {i['key']} — {i['summary']} — block bởi {', '.join(i.get('blocked_by', []))}")
    if conflicts:
        lines.append("\n### Cảnh báo — Jira/GitHub không đồng bộ (Definition of Done)")
        for c in conflicts:
            lines.append(f"- {c}")
    if unassigned:
        lines.append("\n### Cần PM quyết định — chưa có assignee")
        for i in unassigned:
            lines.append(f"- {i['key']} — {i['summary']}")

    lines.append(f"\n_Nguồn: Jira sprint {sprint.get('id')}, GitHub {project.github_repo}. "
                 f"Chế độ dữ liệu: {'demo' if project.is_demo else 'live'}._")
    return "\n".join(lines)

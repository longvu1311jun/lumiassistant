"""Tool registry: schema cho LLM + dispatcher thực thi (mục 4.4).

LLM chỉ chọn tool + tham số (project_id, ...). Dispatcher:
  1. Ánh xạ project_id -> Project (chặn path tùy ý).
  2. Gọi hàm tool tương ứng.
  3. Ghi audit log (đã che secret).
  4. Với thao tác GHI: không thực thi, chỉ tạo pending action chờ xác nhận.
"""
from __future__ import annotations

from typing import Any, Callable

from ..audit import log_tool_call
from ..config import AppConfig, load_config
from ..confirmation import PendingAction, store
from . import github, jira, local_files, local_git

# ---------------------------------------------------------------------------
# 1. Schema tool cho Claude (JSON Schema rút gọn).
# ---------------------------------------------------------------------------

_PROJECT_ARG = {
    "project_id": {"type": "string", "description": "ID project trong registry, ví dụ 'crm-saas'."}
}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    # --- GitHub / Git ---
    {"name": "get_repository_summary",
     "description": "Tổng quan repository GitHub (branch mặc định, số PR/issue mở, mô tả).",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_recent_commits",
     "description": "Commit gần đây trên GitHub trong N ngày qua.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "since_days": {"type": "integer", "description": "Số ngày lùi lại", "default": 3}},
        "required": ["project_id"]}},
    {"name": "get_open_pull_requests",
     "description": "Danh sách pull request đang mở.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_pull_request_status",
     "description": "Trạng thái chi tiết một PR: merge/CI/review.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "pr_number": {"type": "integer"}}, "required": ["project_id", "pr_number"]}},
    {"name": "get_failed_checks",
     "description": "Các CI check đang thất bại và PR/issue liên quan.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_local_git_status",
     "description": "Trạng thái git của repo cục bộ: branch, file thay đổi, ahead/behind.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    # --- Local files ---
    {"name": "list_project_files",
     "description": "Liệt kê file trong thư mục project (chỉ trong allowlist).",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "subpath": {"type": "string", "description": "Thư mục con tương đối", "default": ""}},
        "required": ["project_id"]}},
    {"name": "read_project_file",
     "description": "Đọc nội dung một file trong project (có giới hạn kích thước).",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "path": {"type": "string"}}, "required": ["project_id", "path"]}},
    {"name": "search_code",
     "description": "Tìm chuỗi trong source code của project (ripgrep).",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "query": {"type": "string"}}, "required": ["project_id", "query"]}},
    # --- Jira ---
    {"name": "get_active_sprint",
     "description": "Sprint đang chạy: tên, mục tiêu, ngày bắt đầu/kết thúc.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_sprint_issues",
     "description": "Toàn bộ issue của sprint hiện tại kèm trạng thái/assignee.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_issue",
     "description": "Chi tiết một Jira issue theo key.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "issue_key": {"type": "string", "description": "Ví dụ CRM-142"}},
        "required": ["project_id", "issue_key"]}},
    {"name": "search_issues",
     "description": "Tìm issue bằng JQL.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "jql": {"type": "string"}}, "required": ["project_id", "jql"]}},
    {"name": "get_blocked_issues",
     "description": "Issue đang bị block trong sprint hiện tại.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_overdue_issues",
     "description": "Issue quá hạn (due date đã qua) nhưng chưa Done.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_unassigned_issues",
     "description": "Issue trong sprint chưa có người phụ trách.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    {"name": "get_workload_by_assignee",
     "description": "Khối lượng công việc theo từng thành viên trong sprint.",
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG}, "required": ["project_id"]}},
    # --- Write (draft, cần xác nhận) ---
    {"name": "propose_jira_issue",
     "description": ("Soạn BẢN NHÁP một Jira issue và đưa vào hàng chờ xác nhận. "
                     "KHÔNG tạo issue thật. Chỉ dùng khi PM muốn tạo task/story/bug. "
                     "Sau khi gọi, hãy báo PM rằng cần bấm xác nhận."),
     "input_schema": {"type": "object", "properties": {**_PROJECT_ARG,
        "issue_type": {"type": "string", "enum": ["Story", "Task", "Bug"]},
        "summary": {"type": "string", "description": "Tiêu đề ngắn gọn"},
        "description": {"type": "string"},
        "acceptance_criteria": {"type": "array", "items": {"type": "string"}},
        "priority": {"type": "string", "enum": ["Highest", "High", "Medium", "Low"], "default": "Medium"},
        "labels": {"type": "array", "items": {"type": "string"}}},
        "required": ["project_id", "issue_type", "summary", "description"]}},
]

# Tên các tool ghi (đi qua confirmation gate).
WRITE_TOOLS = {"propose_jira_issue"}


# ---------------------------------------------------------------------------
# 2. Dispatcher
# ---------------------------------------------------------------------------

def _propose_jira_issue(cfg: AppConfig, project, args: dict, *, conversation_id: str) -> dict:
    ac = args.get("acceptance_criteria") or []
    draft = {
        "issue_type": args["issue_type"],
        "project_key": project.jira_project_key,
        "summary": args["summary"],
        "description": args["description"],
        "acceptance_criteria": ac,
        "priority": args.get("priority", "Medium"),
        "labels": args.get("labels", []),
    }
    summary = (f'Tạo {draft["issue_type"]} "{draft["summary"]}" trong project '
               f'{project.jira_project_key} (priority {draft["priority"]}).')
    action = store.create(
        conversation_id=conversation_id, project_id=project.project_id,
        action_type="create_jira_issue", summary=summary, payload=draft,
    )
    return {
        "status": "pending_confirmation",
        "confirmation_id": action.confirmation_id,
        "confirmation_summary": summary,
        "draft": draft,
        "note": "Bản nháp đã đưa vào hàng chờ. PM cần bấm 'Xác nhận' để thực sự tạo issue.",
    }


# Bảng ánh xạ tool -> hàm. Mỗi hàm nhận (cfg, project, args, ctx).
def _dispatch_read(name: str, cfg: AppConfig, project, args: dict) -> Any:
    if name == "get_repository_summary":
        return github.get_repository_summary(project)
    if name == "get_recent_commits":
        return github.get_recent_commits(project, int(args.get("since_days", 3)))
    if name == "get_open_pull_requests":
        return github.get_open_pull_requests(project)
    if name == "get_pull_request_status":
        return github.get_pull_request_status(project, int(args["pr_number"]))
    if name == "get_failed_checks":
        return github.get_failed_checks(project)
    if name == "get_local_git_status":
        return local_git.get_local_git_status(project)
    if name == "list_project_files":
        return local_files.list_project_files(cfg, project, args.get("subpath", ""))
    if name == "read_project_file":
        return local_files.read_project_file(cfg, project, args["path"])
    if name == "search_code":
        return local_files.search_code(cfg, project, args["query"])
    if name == "get_active_sprint":
        return jira.get_active_sprint(project)
    if name == "get_sprint_issues":
        return jira.get_sprint_issues(project)
    if name == "get_issue":
        return jira.get_issue(project, args["issue_key"])
    if name == "search_issues":
        return jira.search_issues(project, args["jql"])
    if name == "get_blocked_issues":
        return jira.get_blocked_issues(project)
    if name == "get_overdue_issues":
        return jira.get_overdue_issues(project)
    if name == "get_unassigned_issues":
        return jira.get_unassigned_issues(project)
    if name == "get_workload_by_assignee":
        return jira.get_workload_by_assignee(project)
    raise ValueError(f"Tool đọc không xác định: {name}")


def dispatch(name: str, args: dict[str, Any], *, conversation_id: str, user_id: str) -> Any:
    cfg = load_config()
    project_id = args.get("project_id")
    confirmation_id = None
    error = None
    result: Any = None
    try:
        if not project_id:
            raise ValueError("Thiếu project_id.")
        project = cfg.get_project(project_id)
        if name in WRITE_TOOLS:
            result = _propose_jira_issue(cfg, project, args, conversation_id=conversation_id)
            confirmation_id = result.get("confirmation_id")
        else:
            result = _dispatch_read(name, cfg, project, args)
        return result
    except Exception as exc:  # noqa: BLE001 — trả lỗi có kiểm soát cho LLM
        error = f"{type(exc).__name__}: {exc}"
        result = {"error": error}
        return result
    finally:
        log_tool_call(
            conversation_id=conversation_id, user_id=user_id, project_id=project_id,
            tool_name=name, arguments=args, result=result,
            confirmation_id=confirmation_id, error=error,
        )


# ---------------------------------------------------------------------------
# 3. Executor thật cho thao tác ghi (chỉ chạy sau khi PM xác nhận).
# ---------------------------------------------------------------------------

def _execute_create_jira_issue(action: PendingAction) -> dict:
    cfg = load_config()
    project = cfg.get_project(action.project_id)
    payload = action.payload
    if project.is_demo or not jira._jira_ready():  # noqa: SLF001
        # Demo/không có token: mô phỏng tạo issue để hoàn tất luồng.
        return {"simulated": True, "created_key": f"{payload['project_key']}-NEW",
                "message": "Đã mô phỏng tạo issue (demo mode)."}
    # Live: gọi Jira REST tạo issue thật.
    import os

    import httpx
    base = os.getenv("JIRA_BASE_URL", "").rstrip("/")
    auth = (os.getenv("JIRA_EMAIL", ""), os.getenv("JIRA_API_TOKEN", ""))
    body = {
        "fields": {
            "project": {"key": payload["project_key"]},
            "issuetype": {"name": payload["issue_type"]},
            "summary": payload["summary"],
            "description": {
                "type": "doc", "version": 1,
                "content": [{"type": "paragraph",
                             "content": [{"type": "text", "text": payload["description"]}]}],
            },
            "labels": payload.get("labels", []),
        }
    }
    with httpx.Client(base_url=f"{base}/rest/api/3", auth=auth, timeout=20) as c:
        r = c.post("/issue", json=body)
        r.raise_for_status()
        return {"simulated": False, "created_key": r.json().get("key")}


# Đăng ký executor khi import module.
store.register_executor("create_jira_issue", _execute_create_jira_issue)

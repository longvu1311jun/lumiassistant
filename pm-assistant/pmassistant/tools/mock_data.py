"""Dữ liệu demo cho project mode=demo.

Khớp với các ví dụ trong kế hoạch (CRM-142, PR #87, CI failed) để PM có thể
chạy thử toàn bộ luồng báo cáo sprint mà không cần token GitHub/Jira thật.
Mọi timestamp neo quanh "hôm nay" = 2026-08-13 cho nhất quán khi demo.
"""
from __future__ import annotations

TODAY = "2026-08-13"

ACTIVE_SPRINT = {
    "id": 42,
    "name": "Sprint CRM 08",
    "state": "active",
    "goal": "Hoàn thiện module quản lý khách hàng: import, phân quyền, export.",
    "startDate": "2026-08-04",
    "endDate": "2026-08-15",
}

# Danh sách issue của sprint hiện tại.
ISSUES = [
    {
        "key": "CRM-140", "summary": "Import khách hàng từ CSV",
        "status": "Done", "assignee": "Lan Nguyen", "story_points": 5,
        "due": "2026-08-10", "labels": ["customer"], "blocked_by": [],
        "pr": 84, "acceptance_met": True,
    },
    {
        "key": "CRM-141", "summary": "Validate dữ liệu import trùng lặp",
        "status": "Done", "assignee": "Lan Nguyen", "story_points": 3,
        "due": "2026-08-11", "labels": ["customer"], "blocked_by": [],
        "pr": 85, "acceptance_met": True,
    },
    {
        "key": "CRM-142", "summary": "Phân quyền xem lead theo nhóm",
        "status": "Done", "assignee": "Minh Tran", "story_points": 8,
        "due": "2026-08-12", "labels": ["security", "customer"], "blocked_by": [],
        "pr": 87, "acceptance_met": False,  # Jira Done nhưng PR chưa merge + CI fail
    },
    {
        "key": "CRM-150", "summary": "Export danh sách khách hàng ra Excel",
        "status": "In Progress", "assignee": "Hoa Pham", "story_points": 5,
        "due": "2026-08-14", "labels": ["customer"], "blocked_by": [],
        "pr": 90, "acceptance_met": False,
    },
    {
        "key": "CRM-151", "summary": "Bộ lọc nâng cao cho danh sách lead",
        "status": "In Progress", "assignee": "Minh Tran", "story_points": 5,
        "due": "2026-08-15", "labels": ["lead"], "blocked_by": [],
        "pr": None, "acceptance_met": False,
    },
    {
        "key": "CRM-155", "summary": "Trang cấu hình vai trò người dùng",
        "status": "To Do", "assignee": None, "story_points": 8,
        "due": "2026-08-15", "labels": ["security"], "blocked_by": [],
        "pr": None, "acceptance_met": False,
    },
    {
        "key": "CRM-160", "summary": "API audit log cho thao tác nhạy cảm",
        "status": "In Progress", "assignee": "Hoa Pham", "story_points": 3,
        "due": "2026-08-13", "labels": ["security"], "blocked_by": ["CRM-142"],
        "pr": None, "acceptance_met": False,
    },
    {
        "key": "CRM-162", "summary": "Xác nhận phạm vi export dữ liệu khách hàng",
        "status": "To Do", "assignee": "Lan Nguyen", "story_points": 2,
        "due": "2026-08-09", "labels": ["customer"], "blocked_by": [],
        "pr": None, "acceptance_met": False,  # quá hạn
    },
]

# GitHub pull requests (map tới issue qua key trong tiêu đề/branch).
PULL_REQUESTS = [
    {
        "number": 84, "title": "CRM-140 Import khách hàng từ CSV",
        "state": "merged", "merged": True, "branch": "feature/CRM-140-import-csv",
        "base": "main", "author": "lan-nguyen", "reviews": "approved",
        "ci": "passed", "updated_at": "2026-08-10T09:12:00+07:00",
    },
    {
        "number": 85, "title": "CRM-141 Validate import trùng lặp",
        "state": "merged", "merged": True, "branch": "feature/CRM-141-dedupe",
        "base": "main", "author": "lan-nguyen", "reviews": "approved",
        "ci": "passed", "updated_at": "2026-08-11T14:03:00+07:00",
    },
    {
        "number": 87, "title": "CRM-142 Phân quyền xem lead theo nhóm",
        "state": "open", "merged": False, "branch": "feature/CRM-142-lead-scope",
        "base": "main", "author": "minh-tran", "reviews": "changes_requested",
        "ci": "failed", "updated_at": "2026-08-12T18:40:00+07:00",
    },
    {
        "number": 90, "title": "CRM-150 Export khách hàng ra Excel",
        "state": "open", "merged": False, "branch": "feature/CRM-150-export-xlsx",
        "base": "main", "author": "hoa-pham", "reviews": "pending",
        "ci": "passed", "updated_at": "2026-08-13T08:20:00+07:00",
    },
]

# CI checks gần nhất.
FAILED_CHECKS = [
    {
        "pr": 87, "issue": "CRM-142", "workflow": "backend-tests",
        "job": "pytest", "status": "failed",
        "detail": "3 test phân quyền thất bại: test_lead_scope_group_filter",
        "updated_at": "2026-08-12T18:38:00+07:00",
    },
]

RECENT_COMMITS = [
    {"sha": "a1b2c3d", "message": "CRM-150 export service: stream rows to xlsx",
     "author": "Hoa Pham", "date": "2026-08-13T08:15:00+07:00"},
    {"sha": "e4f5g6h", "message": "CRM-142 fix group scope query (WIP)",
     "author": "Minh Tran", "date": "2026-08-12T18:30:00+07:00"},
    {"sha": "i7j8k9l", "message": "CRM-141 add dedupe validator + tests",
     "author": "Lan Nguyen", "date": "2026-08-11T13:50:00+07:00"},
    {"sha": "m0n1o2p", "message": "CRM-140 import CSV parser",
     "author": "Lan Nguyen", "date": "2026-08-10T09:00:00+07:00"},
]

REPO_SUMMARY = {
    "full_name": "company/crm-saas",
    "default_branch": "main",
    "open_prs": 2,
    "open_issues": 7,
    "description": "CRM SaaS — quản lý khách hàng, lead và phân quyền.",
    "pushed_at": "2026-08-13T08:15:00+07:00",
}

LOCAL_GIT_STATUS = {
    "branch": "feature/CRM-150-export-xlsx",
    "clean": False,
    "ahead": 1,
    "behind": 0,
    "modified": ["src/export/xlsx_writer.py", "tests/test_export.py"],
    "untracked": ["src/export/__scratch.py"],
}

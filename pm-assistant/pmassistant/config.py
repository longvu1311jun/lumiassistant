"""Nạp cấu hình project registry + permissions.

Nguyên tắc (mục 6.3, 4.3): tool chỉ nhận `project_id`; backend ánh xạ sang
folder / repo / jira project. LLM không bao giờ thấy đường dẫn tuyệt đối.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class DonePolicy:
    jira_status: str = "Done"
    require_pr_merged: bool = True
    require_ci_pass: bool = True


@dataclass
class Project:
    project_id: str
    name: str
    mode: str = "demo"  # demo | live
    local_path: Path | None = None
    github_repo: str | None = None
    jira_project_key: str | None = None
    default_branch: str = "main"
    allowed_web_domains: list[str] = field(default_factory=list)
    done_policy: DonePolicy = field(default_factory=DonePolicy)

    @property
    def is_demo(self) -> bool:
        return self.mode == "demo"


@dataclass
class Permissions:
    allowed_commands: list[str] = field(default_factory=list)
    max_file_read_bytes: int = 200_000
    ignore_globs: list[str] = field(default_factory=list)


@dataclass
class AppConfig:
    projects: dict[str, Project]
    permissions: Permissions

    def get_project(self, project_id: str) -> Project:
        if project_id not in self.projects:
            raise KeyError(
                f"project_id '{project_id}' không có trong registry. "
                f"Các project hợp lệ: {', '.join(self.projects) or '(trống)'}"
            )
        return self.projects[project_id]


def _resolve_local_path(raw: str | None) -> Path | None:
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    return p


def _load_permissions() -> Permissions:
    # permissions.yaml là tùy chọn; nếu không có thì dùng .example.
    for name in ("permissions.yaml", "permissions.example.yaml"):
        path = ROOT / "config" / name
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            return Permissions(
                allowed_commands=data.get("allowed_commands", []),
                max_file_read_bytes=int(data.get("max_file_read_bytes", 200_000)),
                ignore_globs=data.get("ignore_globs", []),
            )
    return Permissions()


@lru_cache(maxsize=1)
def load_config() -> AppConfig:
    cfg_path_raw = os.getenv("PM_ASSISTANT_CONFIG", "config/projects.yaml")
    cfg_path = _resolve_local_path(cfg_path_raw)
    if cfg_path is None or not cfg_path.exists():
        # fallback sang example để app vẫn chạy demo được.
        cfg_path = ROOT / "config" / "projects.example.yaml"

    data: dict[str, Any] = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    projects: dict[str, Project] = {}
    for pid, pdata in (data.get("projects") or {}).items():
        dp = pdata.get("done_policy") or {}
        projects[pid] = Project(
            project_id=pid,
            name=pdata.get("name", pid),
            mode=pdata.get("mode", "demo"),
            local_path=_resolve_local_path(pdata.get("local_path")),
            github_repo=pdata.get("github_repo"),
            jira_project_key=pdata.get("jira_project_key"),
            default_branch=pdata.get("default_branch", "main"),
            allowed_web_domains=pdata.get("allowed_web_domains", []) or [],
            done_policy=DonePolicy(
                jira_status=dp.get("jira_status", "Done"),
                require_pr_merged=bool(dp.get("require_pr_merged", True)),
                require_ci_pass=bool(dp.get("require_ci_pass", True)),
            ),
        )

    return AppConfig(projects=projects, permissions=_load_permissions())

"""Đọc trạng thái Git của repo cục bộ (chỉ lệnh read-only, allowlist)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from ..config import Project
from . import mock_data
from .local_files import AccessDenied, _project_root


def _git(root: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True, text=True, timeout=15,
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "git error")
    return out.stdout


def get_local_git_status(project: Project) -> dict:
    if project.is_demo:
        return {**mock_data.LOCAL_GIT_STATUS, "_source": "demo"}
    root = _project_root(project)
    if not (root / ".git").exists():
        raise AccessDenied(f"'{project.name}' không phải một git repo cục bộ.")
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    porcelain = _git(root, "status", "--porcelain").splitlines()
    modified = [l[3:] for l in porcelain if l and l[0] in "M ARC" and not l.startswith("??")]
    untracked = [l[3:] for l in porcelain if l.startswith("??")]
    ahead = behind = 0
    try:
        counts = _git(root, "rev-list", "--left-right", "--count", "@{u}...HEAD").split()
        if len(counts) == 2:
            behind, ahead = int(counts[0]), int(counts[1])
    except RuntimeError:
        pass  # không có upstream
    return {
        "branch": branch,
        "clean": not porcelain,
        "ahead": ahead,
        "behind": behind,
        "modified": modified[:50],
        "untracked": untracked[:50],
        "_source": "git",
    }

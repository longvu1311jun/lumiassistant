"""Truy cập file cục bộ — CHỈ trong local_path của project (allowlist, mục 4.3).

Mọi path do LLM đưa vào đều được resolve và kiểm tra nằm trong gốc project;
đường dẫn thoát ra ngoài (../, symlink) bị từ chối.
"""
from __future__ import annotations

import fnmatch
import subprocess
from pathlib import Path

from ..config import AppConfig, Project


class AccessDenied(Exception):
    pass


def _project_root(project: Project) -> Path:
    if project.local_path is None:
        raise AccessDenied(f"Project '{project.project_id}' chưa cấu hình local_path.")
    root = project.local_path
    if not root.exists():
        raise AccessDenied(f"local_path không tồn tại: {root}")
    return root.resolve()


def _safe_resolve(project: Project, rel: str) -> Path:
    root = _project_root(project)
    candidate = (root / rel).resolve()
    if candidate != root and root not in candidate.parents:
        raise AccessDenied(
            f"Đường dẫn '{rel}' nằm ngoài phạm vi cho phép của project."
        )
    return candidate


def _ignored(rel_posix: str, ignore_globs: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel_posix, pat) for pat in ignore_globs)


def list_project_files(cfg: AppConfig, project: Project, subpath: str = "") -> dict:
    root = _project_root(project)
    base = _safe_resolve(project, subpath) if subpath else root
    files: list[str] = []
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if _ignored(rel, cfg.permissions.ignore_globs):
            continue
        files.append(rel)
        if len(files) >= 500:
            break
    return {"root": project.name, "count": len(files), "files": sorted(files)}


def read_project_file(cfg: AppConfig, project: Project, path: str) -> dict:
    target = _safe_resolve(project, path)
    if not target.is_file():
        raise AccessDenied(f"Không phải file hoặc không tồn tại: {path}")
    rel = target.relative_to(_project_root(project)).as_posix()
    if _ignored(rel, cfg.permissions.ignore_globs):
        raise AccessDenied(f"File '{path}' nằm trong danh sách bị bỏ qua.")
    limit = cfg.permissions.max_file_read_bytes
    data = target.read_bytes()[: limit + 1]
    truncated = len(data) > limit
    text = data[:limit].decode("utf-8", errors="replace")
    return {
        "path": rel,
        "truncated": truncated,
        "bytes": min(len(data), limit),
        "content": text,
    }


def search_code(cfg: AppConfig, project: Project, query: str, max_results: int = 40) -> dict:
    """Tìm nội dung bằng ripgrep nếu có; fallback sang Python."""
    root = _project_root(project)
    matches: list[dict] = []
    rg = _rg_search(root, query, cfg.permissions.ignore_globs, max_results)
    if rg is not None:
        matches = rg
    else:
        matches = _py_search(root, query, cfg.permissions.ignore_globs, max_results)
    return {"query": query, "count": len(matches), "matches": matches}


def _rg_search(root: Path, query: str, ignore: list[str], limit: int) -> list[dict] | None:
    cmd = ["rg", "--line-number", "--no-heading", "--max-count", "5", "--color", "never"]
    for pat in ignore:
        cmd += ["--glob", f"!{pat}"]
    cmd += ["--", query, str(root)]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except (FileNotFoundError, subprocess.SubprocessError):
        return None
    results: list[dict] = []
    for line in out.stdout.splitlines():
        parts = line.split(":", 2)
        if len(parts) < 3:
            continue
        fpath, lineno, snippet = parts
        try:
            rel = Path(fpath).resolve().relative_to(root).as_posix()
        except ValueError:
            rel = fpath
        results.append({"file": rel, "line": int(lineno), "text": snippet.strip()[:200]})
        if len(results) >= limit:
            break
    return results


def _py_search(root: Path, query: str, ignore: list[str], limit: int) -> list[dict]:
    results: list[dict] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if _ignored(rel, ignore):
            continue
        try:
            for i, line in enumerate(p.read_text("utf-8", errors="ignore").splitlines(), 1):
                if query.lower() in line.lower():
                    results.append({"file": rel, "line": i, "text": line.strip()[:200]})
                    if len(results) >= limit:
                        return results
        except OSError:
            continue
    return results

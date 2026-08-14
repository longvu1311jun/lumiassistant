"""Audit log (mục 12): ghi mọi tool call ra JSONL, đã che secret.

Các trường: timestamp, conversation_id, user_id, project_id, tool_name,
arguments_redacted, result_summary, confirmation_id.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import ROOT

_SECRET_KEYS = re.compile(r"(token|secret|password|api[_-]?key|authorization)", re.I)
_TOKENISH = re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|[A-Za-z0-9_\-]{32,})\b")


def _audit_path() -> Path:
    raw = os.getenv("PM_ASSISTANT_AUDIT_LOG", "audit/audit.log.jsonl")
    p = Path(raw)
    if not p.is_absolute():
        p = ROOT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def redact(value: Any) -> Any:
    """Che secret trong dict/list/str trước khi log hoặc đưa vào prompt."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if _SECRET_KEYS.search(str(k)):
                out[k] = "***REDACTED***"
            else:
                out[k] = redact(v)
        return out
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return _TOKENISH.sub("***REDACTED***", value)
    return value


def _summarize(result: Any, limit: int = 400) -> str:
    try:
        text = json.dumps(result, ensure_ascii=False, default=str)
    except TypeError:
        text = str(result)
    return text if len(text) <= limit else text[:limit] + "…"


def log_tool_call(
    *,
    conversation_id: str,
    user_id: str,
    project_id: str | None,
    tool_name: str,
    arguments: dict[str, Any],
    result: Any,
    confirmation_id: str | None = None,
    error: str | None = None,
) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "conversation_id": conversation_id,
        "user_id": user_id,
        "project_id": project_id,
        "tool_name": tool_name,
        "arguments_redacted": redact(arguments),
        "result_summary": None if error else _summarize(result),
        "confirmation_id": confirmation_id,
        "error": error,
    }
    with _audit_path().open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

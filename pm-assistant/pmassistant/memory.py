"""Bộ nhớ hội thoại (mục 6.7) — có lưu xuống đĩa để không mất khi tắt server.

- Session memory: lịch sử message của một conversation_id, giữ trong RAM và
  đồng bộ ra file JSON (sessions/<id>.json) sau mỗi lượt.
- Project / preference memory: chưa tự động ghi (giai đoạn sau).

Lịch sử ở ĐỊNH DẠNG TRUNG LẬP (xem llm.py) nên đổi provider không hỏng bộ nhớ.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from .config import ROOT

_SESSION_DIR = ROOT / "sessions"
_SAFE_ID = re.compile(r"[^A-Za-z0-9_\-]")


class SessionMemory:
    def __init__(self, max_turns: int = 40) -> None:
        self._threads: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._loaded: set[str] = set()
        self._max = max_turns * 2  # user + assistant mỗi turn
        _SESSION_DIR.mkdir(parents=True, exist_ok=True)

    # ---- path helpers ----
    def _path(self, conversation_id: str) -> Path:
        safe = _SAFE_ID.sub("_", conversation_id)[:80]
        return _SESSION_DIR / f"{safe}.json"

    def _ensure_loaded(self, conversation_id: str) -> None:
        if conversation_id in self._loaded:
            return
        self._loaded.add(conversation_id)
        path = self._path(conversation_id)
        if path.exists():
            try:
                self._threads[conversation_id] = json.loads(path.read_text("utf-8"))
            except (OSError, json.JSONDecodeError):
                self._threads[conversation_id] = []

    # ---- public API ----
    def history(self, conversation_id: str) -> list[dict[str, Any]]:
        self._ensure_loaded(conversation_id)
        return self._threads[conversation_id]

    def append(self, conversation_id: str, message: dict[str, Any]) -> None:
        thread = self.history(conversation_id)
        thread.append(message)
        self._trim(thread)
        self.save(conversation_id)

    def record(self, conversation_id: str, role: str, content: str) -> None:
        """Ghi nhanh một message text (dùng cho luồng fallback/không LLM)."""
        self.append(conversation_id, {"role": role, "content": content})

    def save(self, conversation_id: str) -> None:
        self._trim(self._threads[conversation_id])
        try:
            self._path(conversation_id).write_text(
                json.dumps(self._threads[conversation_id], ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass

    def reset(self, conversation_id: str) -> None:
        self._threads.pop(conversation_id, None)
        self._loaded.discard(conversation_id)
        try:
            self._path(conversation_id).unlink(missing_ok=True)
        except OSError:
            pass

    def display_transcript(self, conversation_id: str) -> list[dict[str, str]]:
        """Rút gọn lịch sử thành bong bóng chat để hiển thị lại khi tải trang.

        Chỉ lấy lượt user và câu trả lời assistant có nội dung text; bỏ qua các
        message tool và assistant chỉ chứa tool_use.
        """
        out: list[dict[str, str]] = []
        for msg in self.history(conversation_id):
            if msg.get("_ephemeral"):
                continue  # lời thúc nội bộ / bản nháp deferral -> không hiển thị
            role = msg.get("role")
            content = msg.get("content")
            if role == "user" and isinstance(content, str):
                out.append({"who": "user", "text": content})
            elif role == "assistant" and isinstance(content, str) and content.strip():
                out.append({"who": "bot", "text": content})
        return out

    # ---- internal ----
    def _trim(self, thread: list[dict[str, Any]]) -> None:
        if len(thread) <= self._max:
            return
        del thread[: len(thread) - self._max]
        # Cắt tiếp cho tới ranh giới lượt sạch (bắt đầu bằng user text) để tránh
        # bỏ sót cặp tool_use/tool_result khi gửi lại cho LLM.
        while thread and not (thread[0].get("role") == "user"
                              and isinstance(thread[0].get("content"), str)):
            del thread[0]


session_memory = SessionMemory()

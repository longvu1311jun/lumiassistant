"""Confirmation gate (mục 4.1, 12).

Thao tác ghi ra ngoài (tạo Jira issue, comment...) KHÔNG chạy ngay. LLM chỉ
tạo bản nháp; bản nháp được lưu như "pending action" và chờ PM bấm xác nhận.
Chỉ khi PM xác nhận, code (không phải LLM) mới thực thi.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable


@dataclass
class PendingAction:
    confirmation_id: str
    conversation_id: str
    project_id: str
    action_type: str            # ví dụ: "create_jira_issue"
    summary: str                # mô tả PM đọc trước khi xác nhận
    payload: dict[str, Any]
    created_at: str
    status: str = "pending"     # pending | confirmed | rejected | executed | failed
    result: Any = None


class ConfirmationStore:
    """Lưu tạm trong RAM. Đủ cho MVP local; đổi sang DB nếu cần bền vững."""

    def __init__(self) -> None:
        self._items: dict[str, PendingAction] = {}
        # action_type -> hàm thực thi thật (chỉ gọi sau khi PM xác nhận).
        self._executors: dict[str, Callable[[PendingAction], Any]] = {}

    def register_executor(self, action_type: str, fn: Callable[[PendingAction], Any]) -> None:
        self._executors[action_type] = fn

    def create(self, *, conversation_id: str, project_id: str, action_type: str,
               summary: str, payload: dict[str, Any]) -> PendingAction:
        cid = f"cf_{uuid.uuid4().hex[:12]}"
        action = PendingAction(
            confirmation_id=cid,
            conversation_id=conversation_id,
            project_id=project_id,
            action_type=action_type,
            summary=summary,
            payload=payload,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._items[cid] = action
        return action

    def get(self, confirmation_id: str) -> PendingAction | None:
        return self._items.get(confirmation_id)

    def list_pending(self, conversation_id: str | None = None) -> list[PendingAction]:
        return [
            a for a in self._items.values()
            if a.status == "pending"
            and (conversation_id is None or a.conversation_id == conversation_id)
        ]

    def reject(self, confirmation_id: str) -> PendingAction | None:
        action = self._items.get(confirmation_id)
        if action and action.status == "pending":
            action.status = "rejected"
        return action

    def confirm_and_execute(self, confirmation_id: str) -> PendingAction | None:
        action = self._items.get(confirmation_id)
        if action is None:
            return None
        if action.status != "pending":
            return action
        executor = self._executors.get(action.action_type)
        action.status = "confirmed"
        if executor is None:
            action.status = "failed"
            action.result = {"error": f"Không có executor cho '{action.action_type}'."}
            return action
        try:
            action.result = executor(action)
            action.status = "executed"
        except Exception as exc:  # noqa: BLE001
            action.status = "failed"
            action.result = {"error": str(exc)}
        return action


# Singleton dùng chung cho app.
store = ConfirmationStore()

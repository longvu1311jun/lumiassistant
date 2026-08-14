"""Conversation orchestrator (mục 6.2).

Vòng lặp tool-calling độc lập với nhà cung cấp LLM (xem pmassistant/llm.py):
  transcript -> provider -> (tool_use)* -> tool results -> provider -> trả lời.

History được giữ ở ĐỊNH DẠNG TRUNG LẬP nên đổi provider (Claude/DeepSeek/…)
không làm hỏng bộ nhớ hội thoại. Nếu provider chưa có credential, chạy chế độ
báo cáo cục bộ (không LLM) để PM vẫn kiểm chứng dữ liệu.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from .llm import get_provider
from .memory import session_memory
from .prompts import SYSTEM_PROMPT
from .tools import registry
from .tools.fallback import local_sprint_report

MAX_TOOL_ROUNDS = 6
MAX_DEFERRAL_NUDGES = 2  # số lần tự thúc khi model "hứa sẽ làm" mà không gọi tool

# Câu deferral điển hình: model nói sẽ làm rồi dừng, thay vì gọi tool ngay.
_DEFERRAL_RE = re.compile(
    r"(chờ|đợi)\s*(tôi|mình|một|1|chút|lát|xíu)"
    r"|một\s*(chút|lát|xíu|giây|phút)"
    r"|để\s*(tôi|mình)\s*(kiểm tra|xem|tra cứu|tra|check)"
    r"|(tôi|mình)\s*sẽ\s*(kiểm tra|tra cứu|tra|xem|báo|check|lấy)"
    r"|vui lòng\s*(chờ|đợi)"
    r"|hold on|let me (check|look|see)|one moment|just a (moment|sec)",
    re.IGNORECASE,
)


def _looks_like_deferral(text: str) -> bool:
    return bool(text and _DEFERRAL_RE.search(text))


@dataclass
class ChatResult:
    reply: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    pending_confirmations: list[dict[str, Any]] = field(default_factory=list)
    used_llm: bool = True
    provider: str = ""


def chat(
    *,
    message: str,
    conversation_id: str,
    project_id: str,
    user_id: str = "pm",
    provider_id: str | None = None,
    model: str | None = None,
) -> ChatResult:
    try:
        provider = get_provider(provider_id, model)
    except ValueError as exc:
        return ChatResult(reply=f"Cấu hình provider lỗi: {exc}", used_llm=False)

    if not provider.available():
        return _fallback(message=message, project_id=project_id,
                         conversation_id=conversation_id, user_id=user_id,
                         provider_name=provider.name)

    history = session_memory.history(conversation_id)
    snapshot = len(history)  # để roll back nếu vòng tool lỗi giữa chừng
    try:
        return _chat_with_llm(provider=provider, message=message,
                              conversation_id=conversation_id, project_id=project_id,
                              user_id=user_id)
    except Exception as exc:  # noqa: BLE001 — lỗi API/model không được làm sập request
        # Xóa các message dở dang của lượt này (tránh tool_use không có tool_result),
        # rồi ghi lại lượt hỏi + thông báo lỗi ở dạng text sạch cho lịch sử.
        del history[snapshot:]
        reply = (f"Gọi model '{provider.name}' thất bại: {type(exc).__name__}: {exc}\n\n"
                 f"Kiểm tra API key/model hoặc chọn provider khác ở thanh trên.")
        session_memory.record(conversation_id, "user", message)
        session_memory.record(conversation_id, "assistant", reply)
        return ChatResult(reply=reply, used_llm=False, provider=provider.name)


def _chat_with_llm(*, provider, message: str, conversation_id: str,
                   project_id: str, user_id: str) -> ChatResult:
    history = session_memory.history(conversation_id)
    history.append({"role": "user", "content": message})

    system = (SYSTEM_PROMPT
              + f"\n\n## Ngữ cảnh\nproject_id đang được chọn: {project_id!r}. "
                f"Nếu tool cần project_id mà PM không nói khác, dùng giá trị này.")

    tool_calls_made: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    nudges = 0

    for _ in range(MAX_TOOL_ROUNDS + MAX_DEFERRAL_NUDGES):
        result = provider.create(system, history, registry.TOOL_SCHEMAS)

        # Ghi message assistant ở định dạng trung lập.
        assistant_msg: dict[str, Any] = {"role": "assistant", "content": result.text}
        if result.tool_calls:
            assistant_msg["tool_calls"] = [
                {"id": tc.id, "name": tc.name, "input": tc.input} for tc in result.tool_calls
            ]
        history.append(assistant_msg)

        if not result.tool_calls:
            # Model chỉ "hứa sẽ làm" mà không gọi tool -> tự thúc tiếp thay vì để PM
            # phải hỏi lại. Bản nháp deferral + lời thúc được đánh dấu ẩn khỏi transcript.
            if nudges < MAX_DEFERRAL_NUDGES and _looks_like_deferral(result.text):
                nudges += 1
                assistant_msg["_ephemeral"] = True
                history.append({"role": "user", "_ephemeral": True, "content": (
                    "Hãy thực hiện NGAY bây giờ: gọi các tool cần thiết và trả lời đầy đủ, "
                    "có dẫn chứng. Đừng chỉ nói sẽ làm.")})
                continue
            session_memory.save(conversation_id)
            return ChatResult(reply=result.text, tool_calls=tool_calls_made,
                              pending_confirmations=pending, used_llm=True,
                              provider=provider.name)

        for tc in result.tool_calls:
            args = dict(tc.input or {})
            args.setdefault("project_id", project_id)
            tool_result = registry.dispatch(
                tc.name, args, conversation_id=conversation_id, user_id=user_id
            )
            tool_calls_made.append({"tool": tc.name, "args": args})
            if isinstance(tool_result, dict) and tool_result.get("status") == "pending_confirmation":
                pending.append(tool_result)
            history.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "name": tc.name,
                "content": json.dumps(tool_result, ensure_ascii=False, default=str),
            })

    session_memory.record(conversation_id, "assistant",
                          "Đã đạt giới hạn số vòng gọi tool. Vui lòng hỏi cụ thể hơn.")
    return ChatResult(
        reply="Đã đạt giới hạn số vòng gọi tool. Vui lòng hỏi cụ thể hơn.",
        tool_calls=tool_calls_made, pending_confirmations=pending,
        used_llm=True, provider=provider.name,
    )


def _fallback(*, message: str, project_id: str, conversation_id: str, user_id: str,
              provider_name: str) -> ChatResult:
    reply = local_sprint_report(project_id, conversation_id=conversation_id, user_id=user_id)
    reply = (f"Provider '{provider_name}' chưa có API key hợp lệ nên đang chạy chế độ "
             f"báo cáo cục bộ (không dùng LLM). Nhập key ở nút Key trên thanh trên để "
             f"hỏi tự nhiên.\n\n" + reply)
    # Lưu lượt này vào lịch sử để hiển thị lại khi tải trang.
    session_memory.record(conversation_id, "user", message)
    session_memory.record(conversation_id, "assistant", reply)
    return ChatResult(reply=reply, used_llm=False, provider=provider_name)

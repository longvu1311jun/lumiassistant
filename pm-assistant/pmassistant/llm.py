"""Lớp provider LLM — cho phép đổi model bằng config, không sửa code.

Lịch sử hội thoại được lưu ở ĐỊNH DẠNG TRUNG LẬP (provider-agnostic). Mỗi
provider tự dịch sang format riêng khi gọi API và chuẩn hóa kết quả trả về.

Định dạng message trung lập:
  {"role": "user", "content": "<text>"}
  {"role": "assistant", "content": "<text>", "tool_calls": [ToolCall...]}
  {"role": "tool", "tool_call_id": "<id>", "name": "<tool>", "content": "<json>"}

Tool schema trung lập = format Anthropic: {name, description, input_schema}.
Provider OpenAI-compatible tự bọc lại thành {type:"function", function:{...}}.

Chọn provider qua .env:
  PM_ASSISTANT_PROVIDER = anthropic | deepseek | openai | openai-compatible
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from . import credentials


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class LLMResult:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class Provider:
    """Giao diện chung. `create` nhận history trung lập, trả LLMResult."""

    name: str = "base"

    def available(self) -> bool:  # có đủ credential để gọi không
        raise NotImplementedError

    def create(self, system: str, history: list[dict], tools: list[dict]) -> LLMResult:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Anthropic (Claude)
# ---------------------------------------------------------------------------

class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model: str) -> None:
        self.model = model

    def _api_key(self) -> str:
        # Ưu tiên key nhập từ UI (RAM), rồi mới tới biến môi trường.
        return credentials.get_api_key("anthropic") or os.getenv("ANTHROPIC_API_KEY", "").strip()

    def available(self) -> bool:
        return bool(self._api_key())

    def _to_messages(self, history: list[dict]) -> list[dict]:
        """Dịch history trung lập -> messages Anthropic.

        Điểm khác biệt chính: tool_result phải nằm trong 1 message role=user,
        và nhiều tool_result liên tiếp gộp chung vào một user turn.
        """
        messages: list[dict] = []
        pending_tool_results: list[dict] = []

        def flush_tools() -> None:
            if pending_tool_results:
                messages.append({"role": "user", "content": list(pending_tool_results)})
                pending_tool_results.clear()

        for msg in history:
            role = msg["role"]
            if role == "tool":
                pending_tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": msg["tool_call_id"],
                    "content": msg["content"],
                })
                continue
            flush_tools()
            if role == "user":
                messages.append({"role": "user", "content": msg["content"]})
            elif role == "assistant":
                content: list[dict] = []
                if msg.get("content"):
                    content.append({"type": "text", "text": msg["content"]})
                for tc in msg.get("tool_calls", []):
                    content.append({"type": "tool_use", "id": tc["id"],
                                    "name": tc["name"], "input": tc["input"]})
                messages.append({"role": "assistant", "content": content or ""})
        flush_tools()
        return messages

    def create(self, system: str, history: list[dict], tools: list[dict]) -> LLMResult:
        from anthropic import Anthropic

        client = Anthropic(api_key=self._api_key())
        resp = client.messages.create(
            model=self.model,
            max_tokens=2000,
            system=system,
            tools=tools,  # schema trung lập đã đúng format Anthropic
            messages=self._to_messages(history),
        )
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        calls = [ToolCall(id=b.id, name=b.name, input=dict(b.input or {}))
                 for b in resp.content if b.type == "tool_use"]
        return LLMResult(text=text, tool_calls=calls)


# ---------------------------------------------------------------------------
# OpenAI-compatible (OpenAI, DeepSeek, Groq, OpenRouter, Ollama, LM Studio…)
# ---------------------------------------------------------------------------

class OpenAICompatProvider(Provider):
    name = "openai-compatible"

    def __init__(self, model: str, base_url: str, api_key_env: str,
                 label: str = "openai-compatible", cred_id: str | None = None) -> None:
        self.model = model
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.name = label
        self.cred_id = cred_id or label

    def _api_key(self) -> str:
        # Ưu tiên key nhập từ UI (RAM), rồi key override chung, rồi key riêng của provider.
        return (credentials.get_api_key(self.cred_id)
                or os.getenv("PM_ASSISTANT_API_KEY", "").strip()
                or os.getenv(self.api_key_env, "").strip())

    def available(self) -> bool:
        return bool(self._api_key())

    def _to_tools(self, tools: list[dict]) -> list[dict]:
        return [{"type": "function",
                 "function": {"name": t["name"], "description": t["description"],
                              "parameters": t["input_schema"]}}
                for t in tools]

    def _to_messages(self, system: str, history: list[dict]) -> list[dict]:
        messages: list[dict] = [{"role": "system", "content": system}]
        for msg in history:
            role = msg["role"]
            if role == "user":
                messages.append({"role": "user", "content": msg["content"]})
            elif role == "assistant":
                m: dict[str, Any] = {"role": "assistant",
                                     "content": msg.get("content") or None}
                if msg.get("tool_calls"):
                    m["tool_calls"] = [
                        {"id": tc["id"], "type": "function",
                         "function": {"name": tc["name"],
                                      "arguments": json.dumps(tc["input"], ensure_ascii=False)}}
                        for tc in msg["tool_calls"]
                    ]
                messages.append(m)
            elif role == "tool":
                messages.append({"role": "tool", "tool_call_id": msg["tool_call_id"],
                                 "content": msg["content"]})
        return messages

    def create(self, system: str, history: list[dict], tools: list[dict]) -> LLMResult:
        from openai import OpenAI

        client = OpenAI(base_url=self.base_url, api_key=self._api_key())
        resp = client.chat.completions.create(
            model=self.model,
            max_tokens=2000,
            tools=self._to_tools(tools),
            messages=self._to_messages(system, history),
        )
        msg = resp.choices[0].message
        calls = []
        for tc in (msg.tool_calls or []):
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, input=args))
        return LLMResult(text=(msg.content or "").strip(), tool_calls=calls)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

# Preset base_url + tên biến env cho từng nhà OpenAI-compatible.
_OPENAI_PRESETS = {
    "openai":    ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "deepseek":  ("https://api.deepseek.com",  "DEEPSEEK_API_KEY"),
    "groq":      ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    # Proxy tổng hợp (OpenAI-compatible) — 500+ model gồm Claude/GPT/DeepSeek.
    "shopaikey": ("https://api.shopaikey.com/v1", "SHOPAIKEY_API_KEY"),
}

# Metadata cho UI: nhãn, model gợi ý, model mặc định. (Chỉ model hỗ trợ tool use.)
PROVIDER_META: dict[str, dict[str, Any]] = {
    "anthropic": {"label": "Anthropic (Claude)", "key_env": "ANTHROPIC_API_KEY",
                  "default_model": "claude-sonnet-5",
                  "models": ["claude-opus-5", "claude-sonnet-5", "claude-haiku-4-5-20251001"]},
    "deepseek":  {"label": "DeepSeek", "key_env": "DEEPSEEK_API_KEY",
                  "default_model": "deepseek-chat", "models": ["deepseek-chat"]},
    "openai":    {"label": "OpenAI", "key_env": "OPENAI_API_KEY",
                  "default_model": "gpt-4o", "models": ["gpt-4o", "gpt-4o-mini"]},
    "groq":      {"label": "Groq", "key_env": "GROQ_API_KEY",
                  "default_model": "llama-3.3-70b-versatile",
                  "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]},
    "shopaikey": {"label": "ShopAIKey (proxy)", "key_env": "SHOPAIKEY_API_KEY",
                  "default_model": "gpt-4o",
                  # Gợi ý; lấy id chính xác ở https://shopaikey.com/models
                  "models": ["gpt-4o", "claude-3-5-sonnet-20240620", "deepseek-chat"]},
    "openai-compatible": {"label": "OpenAI-compatible (tự nhập)", "key_env": "PM_ASSISTANT_API_KEY",
                          "default_model": "", "models": [], "needs_base_url": True},
}


def get_provider(provider: str | None = None, model: str | None = None) -> Provider:
    """Tạo provider. Nếu truyền provider/model (override từ UI) thì ưu tiên,
    ngược lại đọc từ .env."""
    provider = (provider or os.getenv("PM_ASSISTANT_PROVIDER", "anthropic")).strip().lower()
    model = (model or os.getenv("PM_ASSISTANT_MODEL", "")).strip()

    if provider == "anthropic":
        return AnthropicProvider(model=model or "claude-sonnet-5")

    if provider in _OPENAI_PRESETS:
        base_default, key_env = _OPENAI_PRESETS[provider]
        base_url = os.getenv("PM_ASSISTANT_BASE_URL", "").strip() or base_default
        default_model = PROVIDER_META[provider]["default_model"]
        return OpenAICompatProvider(model=model or default_model, base_url=base_url,
                                    api_key_env=key_env, label=provider, cred_id=provider)

    if provider in ("openai-compatible", "custom"):
        # base_url có thể nhập từ UI (RAM) hoặc .env.
        base_url = (credentials.get_base_url("openai-compatible")
                    or os.getenv("PM_ASSISTANT_BASE_URL", "").strip())
        if not base_url:
            raise ValueError("provider=openai-compatible cần PM_ASSISTANT_BASE_URL "
                             "(đặt trong .env hoặc nhập Base URL trên UI).")
        return OpenAICompatProvider(model=model or "local-model", base_url=base_url,
                                    api_key_env="PM_ASSISTANT_API_KEY",
                                    label="custom", cred_id="openai-compatible")

    raise ValueError(f"provider không hợp lệ: {provider!r}")


def list_providers() -> list[dict[str, Any]]:
    """Danh sách provider + trạng thái có key cho UI chọn model."""
    out: list[dict[str, Any]] = []
    env_key_override = bool(os.getenv("PM_ASSISTANT_API_KEY", "").strip())
    for pid, meta in PROVIDER_META.items():
        has_key = (
            credentials.has_key(pid)  # key nhập từ UI (RAM)
            or bool(os.getenv(meta["key_env"], "").strip())
            or (pid != "anthropic" and env_key_override)
        )
        out.append({
            "id": pid,
            "label": meta["label"],
            "models": meta["models"],
            "default_model": meta["default_model"],
            "needs_base_url": meta.get("needs_base_url", False),
            "has_key": has_key,
            "key_source": "ui" if credentials.has_key(pid) else ("env" if has_key else "none"),
        })
    return out

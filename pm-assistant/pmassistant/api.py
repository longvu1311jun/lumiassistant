"""FastAPI service (mục 10, 11).

Endpoint:
  GET  /                     -> web UI
  GET  /api/projects         -> danh sách project
  POST /api/chat             -> gửi 1 lượt hội thoại
  GET  /api/confirmations    -> pending actions
  POST /api/confirm          -> PM xác nhận / từ chối 1 pending action
  POST /api/reset            -> xóa session memory
"""
from __future__ import annotations

import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

load_dotenv()  # nạp .env trước khi import các module đọc env

from . import credentials  # noqa: E402
from .config import ROOT, load_config  # noqa: E402
from .confirmation import store  # noqa: E402
from .llm import PROVIDER_META, list_providers  # noqa: E402
from .memory import session_memory  # noqa: E402
from .orchestrator import chat  # noqa: E402

app = FastAPI(title="PM Assistant", version="0.1.0")


class ChatRequest(BaseModel):
    message: str
    project_id: str
    conversation_id: str | None = None
    provider: str | None = None   # override provider từ UI (tùy chọn)
    model: str | None = None      # override model từ UI (tùy chọn)


class ConfirmRequest(BaseModel):
    confirmation_id: str
    decision: str  # "confirm" | "reject"


class KeyRequest(BaseModel):
    provider: str
    api_key: str | None = None
    base_url: str | None = None   # cho endpoint OpenAI-compatible tùy chỉnh


@app.get("/api/projects")
def list_projects():
    cfg = load_config()
    return {
        "projects": [
            {"id": p.project_id, "name": p.name, "mode": p.mode,
             "github_repo": p.github_repo, "jira_project_key": p.jira_project_key}
            for p in cfg.projects.values()
        ]
    }


@app.get("/api/models")
def models():
    import os
    return {
        "providers": list_providers(),
        "env_default": {
            "provider": os.getenv("PM_ASSISTANT_PROVIDER", "anthropic"),
            "model": os.getenv("PM_ASSISTANT_MODEL", ""),
        },
    }


@app.post("/api/keys")
def set_key(req: KeyRequest):
    """Lưu API key vào RAM server (không ghi đĩa, không trả key ra ngoài)."""
    if req.provider not in PROVIDER_META:
        return {"error": f"provider không hợp lệ: {req.provider}"}
    credentials.set_credential(req.provider, api_key=req.api_key, base_url=req.base_url)
    # Chỉ trả trạng thái, tuyệt đối không echo key.
    return {"ok": True, "provider": req.provider,
            "has_key": credentials.has_key(req.provider)}


@app.post("/api/keys/clear")
def clear_key(req: KeyRequest):
    credentials.clear(req.provider)
    return {"ok": True, "provider": req.provider, "has_key": False}


@app.post("/api/chat")
def post_chat(req: ChatRequest):
    conversation_id = req.conversation_id or f"conv_{uuid.uuid4().hex[:10]}"
    result = chat(
        message=req.message,
        conversation_id=conversation_id,
        project_id=req.project_id,
        provider_id=req.provider,
        model=req.model,
    )
    return {
        "conversation_id": conversation_id,
        "reply": result.reply,
        "used_llm": result.used_llm,
        "provider": result.provider,
        "tool_calls": result.tool_calls,
        "pending_confirmations": result.pending_confirmations,
    }


@app.get("/api/confirmations")
def confirmations(conversation_id: str | None = None):
    return {
        "pending": [
            {"confirmation_id": a.confirmation_id, "summary": a.summary,
             "action_type": a.action_type, "payload": a.payload,
             "project_id": a.project_id}
            for a in store.list_pending(conversation_id)
        ]
    }


@app.post("/api/confirm")
def confirm(req: ConfirmRequest):
    if req.decision == "reject":
        action = store.reject(req.confirmation_id)
    else:
        action = store.confirm_and_execute(req.confirmation_id)
    if action is None:
        return {"error": "confirmation_id không tồn tại."}
    return {
        "confirmation_id": action.confirmation_id,
        "status": action.status,
        "result": action.result,
    }


@app.get("/api/history")
def history(conversation_id: str):
    return {"conversation_id": conversation_id,
            "messages": session_memory.display_transcript(conversation_id)}


@app.post("/api/reset")
def reset(conversation_id: str):
    session_memory.reset(conversation_id)
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    html = (Path(ROOT) / "pmassistant" / "static" / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html)

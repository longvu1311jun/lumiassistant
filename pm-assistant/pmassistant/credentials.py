"""Lưu API key nhập từ UI — CHỈ trong RAM (mục 4.3: quyền tối thiểu).

Nguyên tắc bảo mật:
- KHÔNG ghi key ra đĩa (tránh lộ như file .env bị commit).
- KHÔNG trả key ra ngoài qua bất kỳ endpoint nào (chỉ trả trạng thái có/không).
- KHÔNG đưa key vào prompt của LLM hay audit log.
Key chỉ tồn tại trong tiến trình server; tắt server là mất. Muốn bền vững thì
dùng .env (do người dùng tự quản) thay vì UI.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Credential:
    api_key: str = ""
    base_url: str = ""


# provider_id -> Credential (RAM-only, không persist).
_store: dict[str, Credential] = {}


def set_credential(provider: str, api_key: str | None = None,
                   base_url: str | None = None) -> None:
    cred = _store.setdefault(provider, Credential())
    if api_key is not None:
        cred.api_key = api_key.strip()
    if base_url is not None:
        cred.base_url = base_url.strip()


def get_api_key(provider: str) -> str:
    cred = _store.get(provider)
    return cred.api_key if cred else ""


def get_base_url(provider: str) -> str:
    cred = _store.get(provider)
    return cred.base_url if cred else ""


def has_key(provider: str) -> bool:
    return bool(get_api_key(provider))


def clear(provider: str | None = None) -> None:
    if provider is None:
        _store.clear()
    else:
        _store.pop(provider, None)

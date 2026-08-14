"""Điểm khởi động dev server.

    python run.py

Đọc host/port từ .env (PM_ASSISTANT_HOST / PM_ASSISTANT_PORT).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Chạy được dù được khởi động từ thư mục khác: neo về thư mục chứa run.py.
_HERE = Path(__file__).resolve().parent
os.chdir(_HERE)
sys.path.insert(0, str(_HERE))

from dotenv import load_dotenv  # noqa: E402

# Windows console mặc định cp1252 -> ép UTF-8 để in được tiếng Việt/biểu tượng.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

load_dotenv(_HERE / ".env")


def main() -> None:
    import uvicorn

    host = os.getenv("PM_ASSISTANT_HOST", "localhost")
    # PORT (nếu có, ví dụ do preview/deploy gán) được ưu tiên; nếu không dùng cấu hình.
    port = int(os.getenv("PORT") or os.getenv("PM_ASSISTANT_PORT", "1311"))
    print(f"→ Lumi PM Assistant: http://{host}:{port}")
    uvicorn.run("pmassistant.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()

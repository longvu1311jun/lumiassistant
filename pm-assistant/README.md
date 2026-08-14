# Lumi — Trợ lý PM (PM Assistant)

Hiện thực **Giai đoạn 1** của [`PM_VOICE_ASSISTANT_PLAN.md`](../PM_VOICE_ASSISTANT_PLAN.md):
một trợ lý dự án **dạng text, read-first, trả lời có dẫn chứng**, kết nối
GitHub + Jira + folder dự án, có **confirmation gate** cho mọi thao tác ghi.

Voice (push-to-talk STT/TTS) là Giai đoạn 2 — kiến trúc đã chừa sẵn chỗ cắm.

## Tính năng đã có

- 🧠 Orchestrator gọi tool bằng **Claude** (`claude-sonnet-5` mặc định), có tool-calling loop.
- 🔎 **Tool đọc**: GitHub (repo, commit, PR, CI), Git local, file trong allowlist,
  Jira (sprint, issue, blocker, quá hạn, chưa gán, workload).
- 📐 **Đánh giá tiến độ theo Definition of Done** — không coi "đã code" là "đã xong",
  tự phát hiện Jira/GitHub lệch nhau (vd: Jira Done nhưng PR chưa merge / CI fail).
- ✅ **Write-by-confirmation**: LLM chỉ tạo *bản nháp* Jira; phải bấm xác nhận mới tạo thật.
- 🔒 **Quyền tối thiểu**: chặn path traversal, che secret trong log/prompt, audit log JSONL.
- 🕹️ **Chạy được ngay không cần token**: project `crm-saas` ở `mode: demo` dùng dữ liệu mock
  khớp các ví dụ trong kế hoạch (CRM-142, PR #87, CI failed).
- 🌐 Web UI localhost + API FastAPI (giao diện dark tối giản, font Geist, không emoji —
  theo skill design trong `.claude`).
- 💾 **Lưu lịch sử chat**: transcript được ghi xuống `sessions/<id>.json`, tự hiện lại khi
  tải trang và sống sót qua lần khởi động lại server. Nút "Cuộc trò chuyện mới" để xóa.
- ⌨️ **Enter để gửi**, Shift+Enter xuống dòng (Enter không gửi khi đang gõ tiếng Việt/IME).

## Chạy nhanh (demo, không cần token)

```bash
cd pm-assistant
python -m venv .venv
.venv\Scripts\activate          # Windows;  hoặc: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
python run.py
```

Mở http://127.0.0.1:1311 và thử các câu mẫu (bấm chip).

> Không có `ANTHROPIC_API_KEY` thì app tự chạy **chế độ báo cáo cục bộ** (không LLM)
> để bạn kiểm chứng dữ liệu. Điền key vào `.env` để hỏi tự nhiên bằng ngôn ngữ.

## Chọn / đổi model LLM (đổi bằng config, KHÔNG sửa code)

Model được trừu tượng qua lớp provider ([`pmassistant/llm.py`](pmassistant/llm.py)).
Lịch sử hội thoại lưu ở định dạng trung lập nên đổi nhà cung cấp không hỏng bộ nhớ.

**Claude (mặc định):**
```env
PM_ASSISTANT_PROVIDER=anthropic
PM_ASSISTANT_MODEL=claude-opus-5        # hoặc claude-sonnet-5 / claude-haiku-4-5-20251001
ANTHROPIC_API_KEY=sk-ant-...
```

**DeepSeek** — chỉ đổi 3 dòng:
```env
PM_ASSISTANT_PROVIDER=deepseek
PM_ASSISTANT_MODEL=deepseek-chat        # KHÔNG dùng deepseek-reasoner (thiếu function calling)
DEEPSEEK_API_KEY=sk-...
```

**OpenAI / Groq:** đặt `PM_ASSISTANT_PROVIDER=openai` (hoặc `groq`), `PM_ASSISTANT_MODEL`,
và key tương ứng (`OPENAI_API_KEY` / `GROQ_API_KEY`).

**Bất kỳ endpoint OpenAI-compatible nào** (OpenRouter, Ollama, LM Studio…):
```env
PM_ASSISTANT_PROVIDER=openai-compatible
PM_ASSISTANT_BASE_URL=http://localhost:11434/v1   # ví dụ Ollama
PM_ASSISTANT_MODEL=qwen2.5
PM_ASSISTANT_API_KEY=                              # nếu endpoint cần
```

> 💡 **Đổi ngay trên web UI:** góc phải màn hình có dropdown chọn provider + ô nhập
> model (không cần sửa `.env`, không cần khởi động lại). Provider nào thiếu key sẽ
> hiển thị ⚠. Lựa chọn được lưu trong trình duyệt. `.env` chỉ còn là mặc định.
>
> 🔑 **Nhập API key trên UI:** bấm nút 🔑 để dán key cho provider đang chọn (và Base URL
> nếu là endpoint OpenAI-compatible tùy chỉnh). Key **chỉ giữ trong RAM của server** —
> không ghi ra đĩa, không lưu trong trình duyệt, không vào log/prompt, không bao giờ được
> trả lại ra ngoài. Tắt server là mất; muốn bền vững thì dùng `.env`. Thứ tự ưu tiên:
> **key nhập trên UI → `.env`**.

> Đổi provider = sửa `.env` rồi khởi động lại `python run.py`. Không có key hợp lệ
> thì app tự chạy chế độ báo cáo cục bộ (không LLM). Điều kiện: model bạn chọn phải
> **hỗ trợ function calling / tool use** (Claude, GPT-4o, deepseek-chat, đa số model
> Qwen/Llama đời mới đều có).

## Dữ liệu thật (GitHub + Jira)

Thêm vào `.env`:

```env
GITHUB_TOKEN=ghp_...            # scope đọc: repo
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=you@company.com
JIRA_API_TOKEN=...
```

Rồi trong `config/projects.yaml` đổi project sang `mode: live` và trỏ
`local_path` / `github_repo` / `jira_project_key` vào dự án thật của bạn.
Backend chỉ nhận `project_id`; LLM không bao giờ thấy đường dẫn tuyệt đối.

## Kiểm thử

```bash
python tests/test_tools.py       # hoặc: python -m pytest -q
```

Kiểm: đếm issue, phát hiện quá hạn, phát hiện mâu thuẫn DoD, chặn path traversal.

## Cấu trúc

```
pm-assistant/
├── run.py                     # khởi động server
├── config/                    # projects.yaml, permissions.yaml (registry + quyền)
├── pmassistant/
│   ├── api.py                 # FastAPI: /api/chat, /api/confirm, ...
│   ├── orchestrator.py        # tool-calling loop với Claude (+ fallback không LLM)
│   ├── prompts.py             # system prompt (read-first, có dẫn chứng)
│   ├── confirmation.py        # confirmation gate cho thao tác ghi
│   ├── memory.py              # session memory
│   ├── audit.py               # audit log + che secret
│   ├── config.py              # nạp project registry / permissions
│   ├── tools/
│   │   ├── registry.py        # schema tool cho LLM + dispatcher + executor
│   │   ├── github.py, jira.py, local_git.py, local_files.py
│   │   ├── fallback.py        # báo cáo sprint cục bộ (ground truth cho eval)
│   │   └── mock_data.py       # dữ liệu demo
│   └── static/index.html      # web UI
├── sample_repo/               # repo mẫu cho tool đọc file (allowlist demo)
└── tests/
```

## Đối chiếu với kế hoạch

| Kế hoạch | Trạng thái |
|---|---|
| Giai đoạn 1 — trợ lý text read-only có dẫn chứng | ✅ |
| Read-first, write-by-confirmation (4.1) | ✅ |
| Trả lời có dẫn chứng, phát hiện mâu thuẫn (4.2, 7) | ✅ |
| Quyền tối thiểu, allowlist, che secret, audit (4.3, 4.4, 12) | ✅ |
| Project registry theo ID (6.3) | ✅ |
| Tool GitHub/Jira/Git/Files đọc (6.4–6.6) | ✅ (đọc) |
| Draft Jira + confirmation (8.2, giai đoạn 3) | ✅ (draft + gate) |
| Voice push-to-talk STT/TTS (giai đoạn 2) | ⏳ chưa làm |
| RAG index tài liệu (6.6) | ⏳ chưa làm |
| Wake word / đa thiết bị (giai đoạn 5) | ⏳ chưa làm |

## Bước tiếp theo gợi ý

1. Hoàn thiện Jira **live** (Agile API + board id cho `get_active_sprint`).
2. Thêm **RAG** cho tài liệu ổn định (PRD, DoD) — `retrieval/` trong kế hoạch.
3. **Voice MVP**: push-to-talk + Whisper (STT) + TTS tiếng Việt, cắm vào `/api/chat`.
4. Mở rộng tool ghi: comment, đổi assignee — đều đi qua `ConfirmationStore`.
```

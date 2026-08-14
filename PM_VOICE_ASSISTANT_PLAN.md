# Định hướng xây dựng trợ lý giọng nói cho PM

## 1. Bối cảnh

Dự án sắp triển khai là một CRM SaaS, sử dụng:

- GitHub để lưu trữ source code, quản lý branch, pull request và CI/CD.
- Jira để quản lý backlog, sprint, tiến độ, blocker và người phụ trách.
- Máy tính cá nhân làm môi trường chạy trợ lý trong giai đoạn đầu.

PM cần một trợ lý có thể tiếp nhận yêu cầu bằng giọng nói, tìm thông tin từ GitHub, Jira và các thư mục dự án, sau đó trả lời như một trợ lý dự án thực thụ.

Ví dụ:

- "Trợ lý, tiến độ sprint hiện tại thế nào?"
- "Task nào đang bị trễ?"
- "Tính năng quản lý khách hàng đã được merge chưa?"
- "Tóm tắt những thay đổi của dự án trong ba ngày gần đây."
- "Tạo giúp tôi một bản nháp task Jira cho yêu cầu phân quyền nhân viên."

## 2. Mục tiêu

Trợ lý cần có các khả năng chính:

1. Nhận câu hỏi hoặc yêu cầu bằng giọng nói.
2. Trả lời bằng cả văn bản và giọng nói.
3. Đọc các thư mục dự án đã được PM cấp quyền.
4. Tra cứu repository, commit, branch, pull request và CI trên GitHub.
5. Tra cứu backlog, sprint, issue, assignee và blocker trên Jira.
6. Tổng hợp thông tin từ nhiều nguồn để báo cáo tiến độ.
7. Ghi nhớ ngữ cảnh hội thoại và các thiết lập của PM.
8. Soạn trước task, báo cáo hoặc bình luận để PM kiểm tra.
9. Chỉ thực hiện thao tác ghi khi PM xác nhận rõ ràng.

## 3. Phạm vi MVP

Phiên bản đầu tiên chỉ chạy local trên máy tính và ưu tiên tính hữu dụng hơn trải nghiệm giống Siri hoàn toàn.

### Trong phạm vi

- Nhấn phím hoặc nút để bắt đầu nói (push-to-talk).
- Speech-to-text tiếng Việt.
- Hội thoại nhiều lượt.
- Text-to-speech tiếng Việt.
- Đọc một hoặc nhiều folder được cấu hình trước.
- Đọc trạng thái Git của repository local.
- Đọc dữ liệu GitHub thông qua API hoặc GitHub CLI.
- Đọc dữ liệu Jira thông qua Jira REST API.
- Tạo báo cáo tiến độ có dẫn chứng.
- Soạn bản nháp Jira issue, comment hoặc báo cáo.
- Yêu cầu xác nhận trước mọi thao tác ghi ra bên ngoài.

### Chưa làm trong MVP

- Wake word chạy liên tục như "Hey Siri".
- Tự động sửa source code.
- Tự động commit, merge, deploy hoặc đóng Jira issue.
- Tự gửi email hoặc tin nhắn mà không xác nhận.
- Truy cập toàn bộ máy tính.
- Tự học không kiểm soát từ tất cả hội thoại.

Sau khi MVP ổn định có thể bổ sung wake word như "Hey Lumi" bằng `openWakeWord`.

## 4. Nguyên tắc thiết kế

### 4.1. Read-first, write-by-confirmation

Các thao tác đọc có thể chạy tự động trong phạm vi được cấp quyền. Các thao tác làm thay đổi dữ liệu phải hiển thị nội dung dự kiến và chờ PM xác nhận.

Ví dụ:

> Tôi chuẩn bị tạo Jira Story "Phân quyền nhân viên theo vai trò" trong project CRM, sprint hiện tại, priority High. Bạn có xác nhận không?

### 4.2. Trả lời có dẫn chứng

Mọi nhận định về tiến độ cần kèm nguồn:

- Jira issue key và trạng thái.
- Pull request hoặc commit tương ứng.
- File hoặc tài liệu được sử dụng.
- Thời điểm dữ liệu được lấy.

Trợ lý không được coi "đã code" là "đã hoàn thành" nếu pull request chưa merge, test chưa đạt hoặc Jira chưa đáp ứng Definition of Done.

### 4.3. Quyền tối thiểu

- Chỉ cho phép đọc những folder nằm trong allowlist.
- GitHub token chỉ có scope cần thiết.
- Jira token chỉ được truy cập project đã cấu hình.
- Không đưa token, secret hoặc file `.env` vào prompt của mô hình.
- Log lại các tool đã gọi và kết quả quan trọng.

### 4.4. Tách suy luận khỏi hành động

LLM quyết định cần gọi công cụ nào, nhưng code ứng dụng chịu trách nhiệm:

- Kiểm tra input.
- Kiểm tra quyền.
- Thực hiện API call.
- Che dữ liệu nhạy cảm.
- Yêu cầu xác nhận.
- Ghi audit log.

## 5. Kiến trúc tổng thể

```text
Microphone / Push-to-talk
          |
          v
Speech-to-Text + Voice Activity Detection
          |
          v
Conversation Orchestrator
          |
          +-------------------+
          |                   |
          v                   v
     LLM / Agent          Memory Store
          |
          v
      Tool Router
          |
          +----------+-----------+-----------+-----------+
          |          |           |           |           |
          v          v           v           v           v
     Local Files   Local Git   GitHub API   Jira API   Web Search
          |          |           |           |           |
          +----------+-----------+-----------+-----------+
                                 |
                                 v
                         Evidence Aggregator
                                 |
                                 v
                       Text response + TTS
```

## 6. Các module chính

### 6.1. Voice client

Trách nhiệm:

- Thu âm từ microphone.
- Push-to-talk.
- Phát hiện người dùng bắt đầu và kết thúc câu nói.
- Hiển thị transcript để PM kiểm tra.
- Phát câu trả lời bằng giọng nói.
- Cho phép PM ngắt lời trợ lý.

Lựa chọn đề xuất:

- MVP đơn giản: Python desktop hoặc web UI chạy ở localhost.
- Realtime tốt hơn: LiveKit Agents hoặc Pipecat.
- Wake word về sau: openWakeWord.

### 6.2. Conversation orchestrator

Đây là trung tâm điều phối:

1. Nhận transcript.
2. Xác định ý định của PM.
3. Lập kế hoạch gọi tool.
4. Thu thập dữ liệu.
5. Kiểm tra độ đầy đủ và mâu thuẫn.
6. Tạo câu trả lời có dẫn chứng.
7. Gửi nội dung sang text-to-speech.

Orchestrator cần duy trì `conversation_id` để hỗ trợ câu hỏi tiếp nối, ví dụ:

- PM: "Sprint hiện tại có task nào bị trễ?"
- Trợ lý: "Có ba task..."
- PM: "Ai đang phụ trách task thứ hai?"

### 6.3. Project registry

Không cho LLM truy cập đường dẫn tùy ý. Cấu hình project theo ID:

```yaml
projects:
  crm-saas:
    name: CRM SaaS
    local_path: C:/Projects/crm-saas
    github_repo: company/crm-saas
    jira_project_key: CRM
    allowed_web_domains:
      - docs.company.com
```

Tool chỉ nhận `project_id`; backend tự ánh xạ sang folder, repository và Jira project tương ứng.

### 6.4. GitHub và Git tools

Các tool đọc cho MVP:

- `get_repository_summary(project_id)`
- `get_recent_commits(project_id, since)`
- `get_open_pull_requests(project_id)`
- `get_pull_request_status(project_id, pr_number)`
- `get_failed_checks(project_id)`
- `get_changed_files(project_id, reference)`
- `search_code(project_id, query)`
- `get_local_git_status(project_id)`

Các tool ghi ở giai đoạn sau:

- `draft_github_issue(...)`
- `post_github_comment(...)`
- `create_branch(...)`
- `open_pull_request(...)`

Mọi tool ghi phải đi qua confirmation gate.

### 6.5. Jira tools

Các tool đọc cho MVP:

- `get_active_sprint(project_id)`
- `get_sprint_issues(project_id, sprint_id)`
- `get_issue(issue_key)`
- `search_issues(project_id, jql)`
- `get_blocked_issues(project_id)`
- `get_overdue_issues(project_id)`
- `get_unassigned_issues(project_id)`
- `get_workload_by_assignee(project_id)`
- `get_recent_issue_activity(project_id, since)`

Các tool ghi sau khi PM xác nhận:

- `create_jira_issue(draft)`
- `update_issue_status(issue_key, status)`
- `assign_issue(issue_key, account_id)`
- `add_issue_comment(issue_key, body)`

Nên sử dụng Jira REST API trực tiếp để dễ kiểm soát quyền, schema và audit log.

### 6.6. Local folder và RAG

Hai kiểu truy cập cần được tách riêng:

#### Truy cập trực tiếp

Dùng khi PM hỏi về file cụ thể, source code hoặc thay đổi mới nhất:

- Liệt kê file bằng `rg --files`.
- Tìm nội dung bằng `rg`.
- Đọc một đoạn file có giới hạn kích thước.
- Bỏ qua `.git`, `node_modules`, build output, secret và file nhị phân.

#### RAG index

Dùng cho tài liệu tương đối ổn định:

- Product requirement document.
- Business rule.
- Meeting note.
- Architecture decision record.
- Definition of Done.
- Quy trình vận hành CRM.

Mỗi chunk cần lưu metadata:

```json
{
  "project_id": "crm-saas",
  "source_path": "docs/customer-module.md",
  "document_type": "requirement",
  "updated_at": "2026-08-11T09:00:00+07:00",
  "commit_sha": "..."
}
```

Không nên chỉ dựa vào RAG để đọc source code. Source code thay đổi thường xuyên và cần được kết hợp với Git diff, symbol search và commit history.

### 6.7. Memory

Phân thành ba loại:

- Session memory: nội dung trong cuộc hội thoại hiện tại.
- Project memory: tên module, milestone, quy ước và quyết định đã xác nhận.
- User preference: cách PM muốn xem báo cáo, ngôn ngữ và mức độ chi tiết.

Không tự động biến mọi câu nói thành memory dài hạn. Chỉ lưu khi:

- PM yêu cầu "hãy ghi nhớ".
- Dữ liệu thuộc danh sách cho phép.
- Hoặc PM xác nhận nội dung do trợ lý đề xuất lưu.

## 7. Cách xác định tiến độ dự án

Trợ lý không nên chỉ đếm số issue đã đóng. Cần tổng hợp nhiều tín hiệu:

```text
Jira plan
  + issue status
  + due date
  + blocker
  + assignee
  + sprint goal

GitHub delivery
  + commit activity
  + pull request status
  + review status
  + CI result
  + merge status

Documentation
  + acceptance criteria
  + Definition of Done
  + milestone
```

Một issue chỉ được xem là hoàn tất về mặt delivery khi thỏa chính sách của dự án, ví dụ:

- Jira ở trạng thái Done.
- Pull request đã merge vào branch mục tiêu.
- CI đã pass.
- Acceptance criteria đã được xác nhận.

Nếu các nguồn mâu thuẫn, trợ lý phải nêu rõ:

> CRM-142 đang ở trạng thái Done trên Jira, nhưng PR #87 chưa merge và CI đang fail. Tôi chưa xem task này là hoàn tất về mặt phát hành.

## 8. Các luồng sử dụng chính

### 8.1. Báo cáo sprint

PM nói:

> "Tóm tắt tiến độ sprint hiện tại."

Trợ lý:

1. Lấy active sprint từ Jira.
2. Lấy danh sách issue và trạng thái.
3. Kiểm tra blocker và issue quá hạn.
4. Ánh xạ issue với branch/PR trên GitHub.
5. Kiểm tra review và CI.
6. Trả lời theo cấu trúc:
   - Mục tiêu sprint.
   - Đã hoàn thành.
   - Đang thực hiện.
   - Có nguy cơ trễ.
   - Blocker.
   - Việc PM cần quyết định.

### 8.2. Tiếp nhận yêu cầu mới

PM nói tự nhiên:

> "Khách hàng doanh nghiệp cần phân quyền để nhân viên chỉ xem lead thuộc nhóm của mình."

Trợ lý hỏi lại những thông tin còn thiếu:

- Đối tượng sử dụng.
- Phạm vi dữ liệu.
- Các role liên quan.
- Hành vi mong muốn.
- Trường hợp ngoại lệ.
- Mức độ ưu tiên.
- Acceptance criteria.

Sau đó tạo bản nháp:

```text
Type: Story
Title: Giới hạn quyền xem lead theo nhóm
Description: ...
Acceptance criteria:
  1. ...
  2. ...
Dependencies: ...
Open questions: ...
```

Chỉ tạo issue trên Jira sau khi PM xác nhận.

### 8.3. Kiểm tra một tính năng

PM hỏi:

> "Tính năng import khách hàng đã xong chưa?"

Trợ lý cần tìm:

- Jira issue liên quan.
- Acceptance criteria.
- Branch và pull request.
- Review status.
- CI/test status.
- Tài liệu hoặc release note.

Không kết luận chỉ dựa trên tên commit.

### 8.4. Daily PM briefing

Trợ lý có thể tạo briefing theo yêu cầu:

- Thay đổi từ lần kiểm tra trước.
- Issue chuyển trạng thái.
- Pull request mới hoặc vừa merge.
- CI thất bại.
- Blocker mới.
- Task gần hoặc đã quá hạn.
- Quyết định đang chờ PM.

## 9. Định dạng phản hồi đề xuất

Vì đây là trợ lý giọng nói, câu trả lời bằng âm thanh nên ngắn. Nội dung chi tiết hiển thị trên màn hình.

Ví dụ giọng nói:

> Sprint hiện tại có 18 task: 9 đã hoàn thành, 6 đang làm và 3 có nguy cơ trễ. Blocker chính là CRM-142 vì pull request chưa qua CI. Tôi đã hiển thị báo cáo chi tiết và các liên kết trên màn hình.

Báo cáo trên màn hình:

```markdown
## Sprint CRM 08

- Hoàn thành: 9/18
- Đang thực hiện: 6/18
- Có nguy cơ: 3/18

### Blocker
- CRM-142 — PR #87 — CI failed

### Cần PM quyết định
- CRM-155 chưa có assignee.
- CRM-162 cần xác nhận phạm vi export dữ liệu.
```

## 10. Stack đề xuất

### Phương án MVP gọn

- Ngôn ngữ backend: Python 3.12+.
- API/local service: FastAPI.
- Agent orchestration: code tool-calling có schema rõ ràng; có thể dùng LangGraph nếu workflow phức tạp.
- Voice: Pipecat hoặc LiveKit Agents.
- Speech-to-text: dịch vụ cloud hỗ trợ tiếng Việt hoặc Whisper chạy local.
- Text-to-speech: dịch vụ cloud hỗ trợ tiếng Việt; có thể thay bằng engine local về sau.
- Database: PostgreSQL; SQLite có thể dùng cho prototype cá nhân.
- Vector store: PostgreSQL + pgvector hoặc Qdrant.
- Local search: ripgrep và Git CLI.
- GitHub: GitHub REST/GraphQL API hoặc GitHub CLI.
- Jira: Jira REST API.
- UI: web app localhost hoặc desktop shell.

### Lý do không khởi đầu bằng hệ thống quá lớn

RAGFlow, Dify và các nền tảng tương tự hữu ích để tham khảo hoặc thử nghiệm, nhưng MVP trợ lý PM cần quyền truy cập local, Git, Jira và confirmation gate rất đặc thù. Một service nhỏ với các tool kiểm soát chặt sẽ dễ bảo mật và tùy chỉnh hơn.

## 11. Cấu trúc source code gợi ý

```text
pm-assistant/
├── apps/
│   ├── api/                  # FastAPI service
│   └── desktop/              # Local web/desktop UI
├── assistant/
│   ├── orchestrator.py
│   ├── prompts/
│   ├── policies/
│   └── confirmation.py
├── voice/
│   ├── stt.py
│   ├── tts.py
│   └── session.py
├── tools/
│   ├── local_files.py
│   ├── local_git.py
│   ├── github.py
│   ├── jira.py
│   └── web.py
├── retrieval/
│   ├── ingestion.py
│   ├── chunking.py
│   ├── indexing.py
│   └── search.py
├── memory/
│   ├── session.py
│   └── project.py
├── audit/
│   └── logger.py
├── config/
│   ├── projects.example.yaml
│   └── permissions.example.yaml
└── tests/
    ├── tools/
    ├── conversations/
    └── evaluations/
```

## 12. Mô hình bảo mật và xác nhận

| Nhóm hành động | Mặc định | Ví dụ |
|---|---|---|
| Đọc | Tự động trong allowlist | Đọc file, Jira issue, PR |
| Phân tích | Tự động | Tổng hợp tiến độ, phát hiện blocker |
| Chạy lệnh an toàn | Theo allowlist | `git status`, test đã cấu hình |
| Tạo bản nháp | Tự động | Draft Jira issue, draft report |
| Ghi ra hệ thống | Phải xác nhận | Tạo issue, comment, đổi assignee |
| Rủi ro cao | Từ chối hoặc xác nhận nâng cao | Merge, deploy, xóa dữ liệu |

Mỗi tool call cần audit các trường:

- `timestamp`
- `conversation_id`
- `user_id`
- `project_id`
- `tool_name`
- `arguments_redacted`
- `result_summary`
- `confirmation_id` nếu có

## 13. Roadmap triển khai

### Giai đoạn 0 — Chuẩn hóa dữ liệu dự án

- Quy định Jira issue key xuất hiện trong branch và pull request.
- Xác định Definition of Done.
- Chuẩn hóa trạng thái Jira.
- Xác định folder/tài liệu được phép đọc.
- Tạo GitHub token và Jira token theo least privilege.

### Giai đoạn 1 — Trợ lý dạng text, read-only

- Chat local bằng văn bản.
- Tool đọc folder và Git local.
- Tool đọc GitHub.
- Tool đọc Jira.
- Báo cáo sprint có dẫn chứng.
- Audit log.

Mục tiêu: chứng minh câu trả lời về tiến độ là chính xác trước khi thêm voice.

### Giai đoạn 2 — Voice MVP

- Push-to-talk.
- STT tiếng Việt.
- TTS tiếng Việt.
- Hội thoại nhiều lượt.
- Có thể ngắt lời trợ lý.
- Hiển thị transcript và nguồn trên màn hình.

### Giai đoạn 3 — Tiếp nhận yêu cầu và thao tác có xác nhận

- Phỏng vấn làm rõ yêu cầu.
- Sinh Jira Story/Bug/Task theo template.
- Confirmation gate.
- Tạo issue và comment sau xác nhận.
- Lưu liên kết giữa Jira và GitHub.

### Giai đoạn 4 — Chủ động hỗ trợ PM

- Daily briefing.
- Cảnh báo task có nguy cơ trễ.
- Phát hiện Jira/GitHub không đồng bộ.
- Theo dõi blocker.
- Gợi ý câu hỏi cần làm rõ trong refinement.

### Giai đoạn 5 — Wake word và đa thiết bị

- openWakeWord trên máy tính.
- Ứng dụng hoặc web client trên điện thoại.
- Siri App Intent nếu triển khai iPhone.
- Đồng bộ memory và quyền giữa các thiết bị.

## 14. Tiêu chí hoàn thành MVP

MVP được coi là đạt khi:

1. PM có thể hỏi bằng giọng nói về sprint hiện tại.
2. Trợ lý lấy đúng dữ liệu Jira và GitHub của project được chọn.
3. Câu trả lời chỉ ra issue/PR/CI làm căn cứ.
4. Trợ lý nhận biết mâu thuẫn giữa Jira và GitHub.
5. Có thể tiếp nhận một yêu cầu bằng giọng nói và tạo Jira draft đầy đủ.
6. Không thể đọc folder nằm ngoài allowlist.
7. Không thể ghi lên Jira/GitHub nếu chưa có xác nhận.
8. Token và secret không xuất hiện trong log hoặc prompt.
9. Có bộ câu hỏi đánh giá lặp lại để đo độ chính xác.
10. Thời gian phản hồi câu hỏi đơn giản đủ tự nhiên cho hội thoại.

## 15. Bộ câu hỏi đánh giá ban đầu

- Sprint hiện tại có bao nhiêu task và bao nhiêu task đã Done?
- Task nào quá hạn nhưng chưa hoàn thành?
- Task nào đang bị block và blocker là gì?
- Pull request nào đang chờ review?
- Có issue Jira nào Done nhưng pull request chưa merge không?
- Có pull request nào đã merge nhưng Jira chưa cập nhật không?
- CI nào đang fail và ảnh hưởng tới issue nào?
- Thành viên nào đang có nhiều task đang làm nhất?
- Trong ba ngày qua dự án thay đổi những gì?
- Tính năng quản lý lead đã đáp ứng acceptance criteria chưa?
- Hãy biến yêu cầu vừa nói thành một Jira Story.

Mỗi câu cần có expected answer hoặc cách kiểm chứng để tránh đánh giá theo cảm giác.

## 16. Quyết định đề xuất

Nên bắt đầu bằng một trợ lý local dạng text và read-only, kết nối GitHub + Jira + folder dự án. Sau khi chất lượng báo cáo tiến độ đạt yêu cầu, bổ sung voice push-to-talk. Wake word và khả năng tự thực hiện hành động được đưa về giai đoạn sau.

Thứ tự này giảm rủi ro vì phần khó nhất không phải chuyển giọng nói thành văn bản, mà là tổng hợp đúng trạng thái dự án từ nhiều nguồn và không thực hiện nhầm hành động.


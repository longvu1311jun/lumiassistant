# Definition of Done — CRM SaaS

Một issue chỉ được xem là hoàn tất về mặt phát hành khi:

1. Jira ở trạng thái **Done**.
2. Pull request đã **merge** vào branch `main`.
3. **CI pass** (backend-tests + frontend-tests).
4. **Acceptance criteria** được PM/QA xác nhận.
5. Có tài liệu hoặc release note nếu là tính năng người dùng thấy được.

Quy ước: mỗi branch và pull request phải chứa Jira issue key, ví dụ
`feature/CRM-142-lead-scope` và tiêu đề PR bắt đầu bằng `CRM-142`.

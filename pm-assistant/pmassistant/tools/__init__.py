"""Tool layer — mọi truy cập ra ngoài (files, git, GitHub, Jira) đi qua đây.

Code ứng dụng (không phải LLM) chịu trách nhiệm kiểm tra quyền, gọi API,
che secret, và trả về dữ liệu kèm dẫn chứng + thời điểm lấy (mục 4.4).
"""

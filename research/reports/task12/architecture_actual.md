# Hình 5.1 — Kiến trúc demo

Vẽ bốn khối chính từ trái sang phải: trình duyệt React/Vite, API Express, PostgreSQL/pgvector và dịch vụ FastAPI. Vẽ Gemini và Cohere là dịch vụ bên ngoài.

```mermaid
flowchart LR
  UI["React/Vite · trình duyệt"] -->|"GET units, legal-documents, health"| API["Express · 3000"]
  UI -->|"POST qa/ask: question, province, method"| API
  UI --- LS["localStorage · tùy chọn, hội thoại"]
  API -->|"Tra cứu SQL, vector search và qa_logs"| DB["PostgreSQL 16 + pgvector · 5432"]
  API -->|"POST /embed khi cần"| EMB["FastAPI · BAAI/bge-m3 · 8001"]
  API -.->|"POST /rerank · nhánh nâng cao"| EMB
  API -->|"Gọi LLM trên nhánh RAG phù hợp"| LLM["Gemini hoặc Cohere"]
```

Đặt nhãn Rule-based, Naive RAG và Modular RAG trong khối Express. Advanced RAG có trong backend và không có trong menu demo. Dùng mũi tên trả về API cho answer, sources và chi tiết kỹ thuật. Không vẽ model E1/E2 như dịch vụ website. Bản đồ là asset SVG tại frontend.

## Đích runtime đã kiểm tra

Vite :5173 → Express :3000 → PostgreSQL ứng dụng done_team_db (16.14, pgvector 0.8.6). Phiên nghiệm thu dùng relay loopback :55439 và PostgreSQL mặc định chỉ đọc. Sơ đồ Hình 5.1 vẽ kiến trúc triển khai, relay là chi tiết chẩn đoán phiên này. Kho ứng dụng có 11 bản ghi legal_documents và 3.263 chunks. FastAPI :8001 và các provider là nhánh triển khai chưa chạy thử ở Phase 2.

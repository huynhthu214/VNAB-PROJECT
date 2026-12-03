# Hiện trạng ứng dụng demo VNAB

- Worktree VNAB-PROJECT trên research/dataset, HEAD 488c3d7a89501ae1ee837fcdf0d67f8c6b46b129. Worktree VNAB-MRC-REVIEW giữ riêng.
- Frontend dùng React 19, Vite 8 và CSS hiện hữu. Điều hướng hash trong App.jsx, danh mục dùng GET /api/v1/units và GET /api/v1/legal-documents, chat dùng POST /api/v1/qa/ask. Lịch sử và lựa chọn UI lưu theo trình duyệt.
- Backend dùng Node.js, Express 5 và pg 8. Cổng mặc định 3000. Bộ điều phối và các nhánh hỏi đáp nằm trong backend/src/controllers/qa.controller.js. Backend ghi qa_logs khi xử lý hỏi đáp và có API ghi feedback.
- PostgreSQL 16 + pgvector và Adminer dùng Docker Compose tại gốc, mặc định 5432 và 8080. Backend đọc DATABASE_URL. Compose chỉ quản lý hai dịch vụ này.
- FastAPI ở 8001 phục vụ POST /embed và /rerank. Khi import app, service nạp BAAI/bge-m3 và BAAI/bge-reranker-v2-m3. Khởi động lạnh có thể cần tải cả hai checkpoint.
- llmProviders.js cấu hình Gemini gemini-3.5-flash-lite và Cohere command-a-plus-05-2026. Các tên này được ghi theo cấu hình code, khả năng gọi thực tế phụ thuộc quyền, quota và môi trường.
- Rule-based đọc dữ liệu cấu trúc. Naive RAG tạo embedding, truy xuất vector và gọi LLM. Modular RAG tra cứu/routing và có nhánh truy xuất/gọi LLM tùy kết quả. Advanced RAG có rewrite/rerank tùy cờ và còn ở backend.
- Biến cấu hình chính gồm PORT, DATABASE_URL, GEMINI_API_KEY, COHERE_API_KEY, DEBUG_PROMPT_LOG, LOOKUP_NORMALIZE, NORMALIZE_VN, các cờ M3_*, VITE_API_BASE_URL và VITE_LOOKUP_API.

## Phạm vi bảo toàn

Các khóa source_hashes trong Execution Lock V4 gồm:

- `backend/src/controllers/qa.controller.js`
- `backend/src/services/llmProviders.js`
- `backend/src/utils/lookupNormalize.js`
- `backend/package.json`
- `backend/package-lock.json`
- `embedding_service/requirements.txt`
- `embedding_service/app.py`
- `backend/src/config/db.js`
- `backend/src/services/e3Telemetry.js`

Kiểm tra git diff theo từng đường dẫn trên không có thay đổi. Runner, collector, ledger, rubric, dataset và artifact formal không nằm trong diff demo. Kiểm tra này so với HEAD, không xử lý sai khác checkout LF/CRLF đã ghi ở Task 11. Hai tài liệu DOCX v4 và kế hoạch là mốc tham chiếu. Mô tả triển khai lấy từ code hiện tại.

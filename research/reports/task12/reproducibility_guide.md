# Hướng dẫn chạy demo trên Windows

Cần Node.js 22.12 trở lên, npm, Python và PostgreSQL 16 có pgvector. Môi trường kiểm tra dùng Node 24.13.0 và npm 11.6.2. Các dependency Node khóa trong package-lock.json. FastAPI và sentence-transformers chưa pin phiên bản trong requirements.txt. Chuẩn bị DB demo đã nạp dữ liệu và vector tương thích trước khi dùng RAG.

## Database

Ở gốc repo, `docker compose config --services` liệt kê db và adminer. Compose gắn schema.sql để khởi tạo volume rỗng. Nó dùng container và volume có tên cố định. Chỉ khi đã xác nhận những tên này dành cho demo mới dùng `docker compose up -d db`. Nếu tên đã thuộc nghiên cứu, dùng PostgreSQL riêng được cấp sẵn. Một DB vừa tạo bằng schema chưa có dữ liệu demo. Không chạy schema trên DB hiện hữu.

Đặt DATABASE_URL trong backend/.env riêng hoặc dùng biến môi trường của phiên shell. QA có thể ghi qa_logs. Chỉ gửi POST vào backend đã trỏ đúng DB demo. Đặt DEBUG_PROMPT_LOG=0. Giữ cấu hình telemetry formal ngoài môi trường demo. GEMINI_API_KEY và COHERE_API_KEY đặt ở backend nếu đã được cấp. Backend có thể yêu cầu provider token lúc khởi tạo SDK ngay cả khi chọn Rule-based. Không đưa key vào frontend hoặc Git.

## Các terminal PowerShell

```powershell
# Terminal 1, từ gốc repository
Set-Location backend
npm.cmd ci
$env:DEBUG_PROMPT_LOG = '0'
npm.cmd start
```

```powershell
# Terminal 2, từ gốc repository. Dùng môi trường Python dành cho demo.
Set-Location embedding_service
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8001
```

```powershell
# Terminal 3, từ gốc repository
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

Mở http://127.0.0.1:5173. Vite proxy /api/v1 đến localhost:3000. Có thể đặt VITE_API_BASE_URL nếu backend demo dùng cổng khác và khởi động lại Vite. Kiểm tra GET http://localhost:3000/api/v1/health. Nếu trả 500, kiểm tra DB demo và DATABASE_URL. Khi RAG không trả lời, kiểm tra quyền provider, quota, embedding ở 8001 và vector đã nạp. VITE_LOOKUP_API=false bật danh mục minh họa riêng, chat trên tỉnh có API vẫn gọi backend.

Dừng Node, Vite và Uvicorn bằng Ctrl+C tại terminal tương ứng. Chỉ dừng Compose nếu đó là stack demo đã khởi động, dùng `docker compose stop db`, giữ volume. Hướng dẫn này phục vụ triển khai demo. Tái lập E3 V4 yêu cầu byte nguồn, snapshot, runtime, lock và checksum tương ứng theo hồ sơ nghiên cứu.

## Phiên runtime Phase 2

Các URL đã xác minh: http://127.0.0.1:5173/, http://127.0.0.1:5173/api/v1/health, http://127.0.0.1:5173/api/v1/units?province_code=HCM và http://127.0.0.1:5173/api/v1/legal-documents. Express ở :3000. Trong lần kiểm tra, TCP Windows :5432 ngắt nên dùng relay tạm :55439 chỉ bind loopback, chuyển vào PostgreSQL của done_team_db qua docker exec. Phiên Express ép giao dịch chỉ đọc và dùng token fixture. Relay thuộc tiến trình kiểm thử, không phải một dịch vụ cần phát hành. Nếu dùng lại cấu hình thông thường, kiểm tra health 200 trước khi gửi câu hỏi. Không chuyển sang container nghiên cứu để xử lý lỗi port.

# Kiểm thử demo · 03/12/2026

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Frontend build và dependency hiện có | PASS | npm.cmd --prefix frontend run build, Vite 8.1.5, 27 modules. |
| Frontend dev server | PASS | Vite chạy loopback và trả HTML cho HTTP GET. |
| Express khởi động | PASS | node src/index.js chạy cổng thử 3912 với giá trị fixture và chuỗi DB loopback cố ý không khả dụng. |
| Health khi DB không khả dụng | PASS | GET /api/v1/health trả HTTP 500 theo nhánh lỗi dự kiến. |
| Health 200 và danh mục DB demo | BLOCKED | Docker client không kết nối Docker Engine. Phiên thử không dùng DB nghiên cứu. |
| Logic số liệu và quan hệ | PASS | Node VM chạy buildStats với một đơn vị cũ có hai ánh xạ, thêm dữ liệu mock, kiểm tra nhãn không sắp xếp và nhãn chưa biết. |
| Rule-based, danh sách phương pháp, synthetic và thông báo lỗi | PASS logic | Node VM thử danh sách phương pháp, nhận diện synthetic, lỗi timeout, và loại bỏ nội dung lỗi backend khỏi thông báo. Không thay cho thao tác trên DOM. |
| Điều hướng năm trang, tra cứu hai chiều, Khám phá, nguồn pháp lý, lịch sử và clipboard | BLOCKED | Edge và Chrome headless đã được thử. Kênh điều khiển không phản hồi và dump DOM không trả kết quả kiểm thử. |
| Responsive 1440×900, 1366×768, 768×1024, 390×844 | BLOCKED | Lượt headless ở bốn kích thước không thu được kết quả DOM. Cần kiểm tra trên trình duyệt tương tác. |
| QA thực tế, ngoài phạm vi và DB thật | NOT RUN | Cần DB demo đã nạp dữ liệu và được xác nhận. |
| Embedding, Gemini và Cohere thật | NOT RUN | Chưa khởi động model hoặc gọi provider. Cần môi trường và quyền riêng cho demo. |
| ESLint | FAIL | 8 lỗi nền, cùng số lượng trước và sau sửa. Gồm React hooks/purity trong ChatTab, ExploreTab, shared và fast refresh trong LookupTab. |
| git diff --check và bảo toàn phạm vi | PASS | Không thay đổi tệp trong source_hashes của Execution Lock, backend, DB, embedding hoặc thư mục bàn giao dataset. Lock khớp checksum. Git nhắc line ending STATUS.md, chưa chuẩn hóa checkout. |

Kiểm tra UI dùng dữ liệu tổng hợp giả lập. Không mở formal test, gold, predictions hay phiếu chi tiết. Không thực hiện POST vào backend thật và không gọi provider. Không tạo ảnh Chương 5 khi chưa có phiên trình duyệt đã kiểm chứng.

## Phase 2 · nghiệm thu runtime 03/12/2026

Thử qua http://127.0.0.1:5173, Vite proxy đến Express :3000. Docker Engine 29.7.2, context desktop-linux, container done_team_db healthy và done_team_adminer đang chạy. Image pgvector/pgvector:pg16, volume done_team_pgdata, network vnab-project_default. Container vnab_e3_db_20261127 đã dừng và không được sử dụng. Kiểm tra SQL qua transaction chỉ đọc cho thấy PostgreSQL 16.14, pgvector 0.8.6.

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Vite và Express | PASS | HTTP 200 trang gốc, health qua proxy 200. |
| Đường TCP Windows :5432 | FAIL | Listener Docker và WSL, kết nối từ Node bị ngắt ở IPv4/IPv6. Chạy API qua relay cục bộ :55439 đến đúng done_team_db, kiểm tra transaction_read_only=on và 3.263 chunks trước khi bật Express. |
| Danh mục tám tỉnh/thành | PASS API | HCM 168, DT 102, VL 124, CT 103, AG 102, CM 64, DN 95, TN 96. Tổng 854 đơn vị mới và 2.487 mục ánh xạ. |
| Số liệu kho ứng dụng | PASS SQL | 8 tỉnh/thành mới, 2.377 đơn vị cũ, 854 đơn vị mới, 2.487 dòng ánh xạ, 11 bản ghi pháp lý, 3.263 chunks. API văn bản trả 9 bản ghi. Thẻ web tính từ danh mục tải và văn bản tham khảo theo logic giao diện. |
| Tra cứu hai chiều và pháp lý | PASS API | Bến Nghé → Phường Sài Gòn. Tra ngược có Bến Nghé. Danh mục có số nghị quyết 1685/NQ-UBTVQH15 và URL. Rule-based trả 1 metadata nguồn chiều đi, 2 chiều ngược. |
| Hỏi ngoài phạm vi | PASS API | “Bạn gợi ý một món ăn sáng được không?” trả HTTP 200 và NO_ANSWER_FOUND. |
| Input rỗng, trên 500 ký tự | PASS API | HTTP 400 với VALIDATION_ERROR cho cả hai. |
| Ghi qa_logs | PASS bảo toàn | Kết nối transaction mặc định chỉ đọc. Các response thành công đều có qa_log_id = null. Chế độ này dùng để kiểm tra demo, không xác minh khả năng ghi log. |
| Lint và build | PASS | Hai lệnh npm.cmd --prefix frontend run lint và npm.cmd --prefix frontend run build thành công sau chỉnh 8 lỗi. |
| Tổng quan, thẻ số liệu, lọc tỉnh, Khám phá, Giới thiệu và tra cứu qua UI | NOT RUN | API danh mục đã PASS. Cần thao tác trình duyệt tương tác. |
| Rule-based mặc định, loading, hiển thị căn cứ, lịch sử, sao chép, hỏi lại, cuộc trò chuyện mới, timeout, xử lý lỗi và responsive qua UI | NOT RUN | Kiểm tra thủ công theo checklist. Không lặp lại headless đã thất bại ở Phase 1. |
| Embedding FastAPI :8001 | BLOCKED | Chưa có listener. Package và cache hai checkpoint có mặt. RAM khả dụng đo khoảng 0,94 GiB, hai checkpoint khoảng 2,27 GB mỗi tệp. Chưa nạp model hoặc tải thêm. |
| Gemini/Cohere thật | NOT RUN | Tên biến provider có cấu hình trong .env. Phiên QA thử chỉ dùng token fixture. Chưa kiểm chứng quota, billing hoặc lượt gọi. |

Backend danh mục listUnits truy vấn unit_mapping rồi chuyển mọi merge_type khác mot_phan thành toan_bo khi dựng old_units. SQL hiện chỉ có 213 mot_phan và 2.274 toan_bo. Điều này mô tả nhãn kho đang phục vụ, chưa chứng minh quan hệ pháp lý từng dòng. Cách chuyển nhãn ảnh hưởng trang Tra cứu, Khám phá và biến thể câu gợi ý dùng dữ liệu này. Không thay backend hoặc pipeline E3. Nếu cần sửa, tạo bản demo riêng, giữ merge_type API, kiểm chứng nguồn và biểu diễn thiếu/không rõ thành chưa xác định.

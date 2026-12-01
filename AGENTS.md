# AGENTS.md — Quy tắc làm việc cho Codex

## Nhiệm vụ và thứ tự đọc
Đọc `RESEARCH_CONTEXT.md`, `VI_TASKS.md`, `CODEX_PROMPTS.md` tại cùng thư mục, rồi đối chiếu báo cáo v4, Ke_hoach.docx, schema.sql và mã nguồn thực tế. Nếu đã có AGENTS.md trong repository, hợp nhất quy tắc, không ghi đè. Phạm vi chính: nhánh dữ liệu của Vi. Mốc ưu tiên 22:00 ngày 27/11/2026 (giờ Việt Nam); Vi OFF 28/11. Không phụ thuộc vào Vi trong ngày đó.

## Quyền hạn và an toàn
- Bắt đầu bằng `git status`, khảo sát cây thư mục và các hướng dẫn lồng nhau. Không reset, stash, checkout đè, xóa file, push, commit hoặc đổi nhánh khi chưa được phép. Đề xuất nhánh research/vi-dataset nếu phù hợp.
- Chỉ tạo/sửa file nghiên cứu trong `research/` theo nhiệm vụ được giao. Không sửa backend/frontend, API, router, prompt, Docker, dependency chung hay phần Thư nếu chưa được duyệt. Không cài package hoặc gọi dịch vụ tính phí khi chưa được phép.
- DB hiện hữu chỉ đọc: dùng tài khoản read-only nếu có; transaction READ ONLY, statement_timeout phù hợp; SELECT metadata trước. Không chạy schema.sql hay migration, seed, reindex, truncate, update, delete, drop, regenerate chunks/embedding. schema.sql có DROP COLUMN embedding và ALTER không idempotent. Không khởi động lại dịch vụ hoặc thay đổi DB. Nếu không kết nối được, báo blocker, chuẩn bị SQL/export từ file nguồn; không bịa kết quả.
- Không in/đưa vào log, git, ZIP hoặc prompt giá trị .env, password, API key, connection string, dữ liệu cá nhân từ qa_logs. Không xuất embedding. Không đọc dữ liệu ngoài phạm vi cần thiết. Dùng biến môi trường và đường dẫn cấu hình; không hardcode bí mật.
- Không sửa raw; lưu snapshot, checksum, nguồn, thời điểm, script và phiên bản. Không ghi đè dataset đã bàn giao; thay đổi tạo v1.1 và changelog. Không tự tải/chia sẻ dữ liệu chưa rõ quyền sử dụng.

## Chuẩn nghiên cứu bắt buộc
- 588 câu là benchmark lịch sử, 4704 là dòng kết quả, không phải 4704 QA. Không dùng output LLM làm gold. Không tự gán verified; phân biệt kiểm cấu trúc, kiểm bằng mapping và đối chiếu pháp lý. Ghi người kiểm, phương pháp, thời điểm và lỗi. Chỉ đưa mẫu đạt tiêu chí đã thống nhất vào bản chính thức; pending để riêng.
- Không tự điền nghị quyết/điều khoản, không gọi context tổng hợp là trích nguyên văn. Đáp án phải đầy đủ, giữ quan hệ toàn bộ/một phần, định danh theo ID và địa phương. Không suy ra địa chỉ cụ thể từ mapping một phần.
- Tách nhóm trước sinh biến thể. Cùng quan hệ, thực thể liên quan, câu đảo chiều, câu không dấu và bằng chứng trùng phải được kiểm tra leakage. Ưu tiên thành phần liên thông đồ thị old/new; nếu không cân bằng, báo Vi quyết định và ghi hạn chế. Không chia ngẫu nhiên từng dòng.
- Test mới do Vi giữ ngoài repo chia sẻ; không đưa câu hỏi, gold, context test, danh sách ID nhóm test vào git/log/manifest công khai. Manifest nội bộ train/dev/test riêng; bản bàn giao chỉ train/dev và số liệu tổng hợp. Không dùng test chọn checkpoint/prompt/ngưỡng. Không tự mở test nếu chưa được phép. Kho tri thức RAG chứa sự kiện test là điều kiện truy xuất, không phải QA train.
- MRC chỉ xuất span liên tục hợp lệ, offset Python Unicode tính từ 0; không ép câu tổng hợp thành span giả. MRC có gold context và QA end-to-end là hai thiết lập riêng. Không tuyên bố train nếu chỉ inference.

## Cách thực thi mỗi task
1. Đọc file thật, xác nhận giả định, nêu kế hoạch ngắn và phạm vi sửa. Nếu thiếu quyền hoặc nguồn, báo rõ; tiếp tục phần không bị chặn.
2. Thực hiện task nhỏ theo CODEX_PROMPTS.md; dùng đường dẫn tương đối, UTF-8, seed cố định, CLI có --help; không phụ thuộc notebook thủ công. Ưu tiên script Python thuần, chỉ thêm dependency nghiên cứu nếu cần và được duyệt.
3. Chạy test bằng fixture giả riêng (không trộn vào dataset thật), sau đó chạy trên nguồn thật nếu được phép. Kiểm tra lỗi, exit code, số dòng, hash và git diff. Không báo PASS nếu chưa chạy.
4. Báo bằng tiếng Việt: file đã đọc/sửa, lệnh đã chạy, số liệu thật, kiểm thử PASS/FAIL/NOT RUN, blocker, quyết định cần Vi duyệt, bước tiếp theo. Không che lỗi hoặc bịa kết quả. Cập nhật `research/STATUS.md` và ghi log đã loại bí mật.

## Definition of done trước OFF
Thư nhận train/dev full QA và MRC, README, schema, thống kê, manifest train/dev, validation log và version/hash; nạp được file và thử tokenize/batch nếu môi trường cho phép. Test được giữ riêng. Nếu chưa đạt, bàn giao pilot nhỏ có nhãn rõ, báo blocker và không gọi là dataset hoàn chỉnh. Không ưu tiên demo hay báo cáo đẹp hơn mốc này.

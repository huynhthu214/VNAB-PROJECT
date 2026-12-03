# Việc còn lại trước khi trình chiếu

- Khởi động DB demo đã nạp dữ liệu và xác minh health 200, rồi kiểm tra toàn bộ luồng tra cứu và Rule-based end-to-end. Docker Engine không phản hồi trong lượt này.
- Kiểm tra rendering và thao tác ở bốn viewport nếu trình duyệt kiểm thử chưa chạy được. Chụp ảnh Chương 5 theo hướng dẫn.
- Kiểm tra embedding và provider thật sau khi có model sẵn, môi trường demo phù hợp và Vi xác nhận quyền/quota/chi phí. Chưa gọi external API.
- Backend directory hiện trả quan hệ hai nhãn. Nếu cần hiện nhãn nguồn chính xác hơn, cần xử lý riêng ở demo backend sau khi nhóm chốt nguồn và không dùng formal test.
- ESLint còn lỗi nền từ React hooks và fast refresh. Không mở rộng việc chỉnh sửa sang refactor các trang đang hoạt động trước hạn nộp.

## Cập nhật Phase 2

- API health, danh mục và Rule-based đã PASS với DB ứng dụng ở chế độ chỉ đọc. TCP trực tiếp Windows :5432 vẫn lỗi. Đường relay cục bộ phục vụ phiên kiểm thử hiện tại.
- Lint đã PASS. Cần đi hết checklist trình duyệt và chụp ảnh thật trước nghiệm thu.
- Embedding chưa chạy do RAM khả dụng thấp. Khi đủ RAM và đã bật FastAPI, kiểm tra local /openapi.json và POST /embed bằng văn bản minh họa, xác nhận 1.024 chiều và giá trị hữu hạn.
- Đề xuất smoke RAG tối thiểu hai câu gọi endpoint, một Naive RAG và một Modular RAG. Dùng Gemini gemini-3.5-flash-lite nếu Vi xác nhận dự án, model, quota và mức chi cho phép. Dùng ví dụ công khai Bến Nghé → Sài Gòn, ưu tiên biến thể hỏi giải thích khi thử Modular; Modular có thể tự trả lời bằng tra cứu nên số lượt SDK thực tế cần ghi riêng. Nếu dùng Cohere, model hiện tại command-a-plus-05-2026, cần xác nhận tier và quota tương ứng. Dừng khi quota không đủ, không retry tự động, không tăng ngân sách. Chưa có dữ liệu để khẳng định giá hay hạn mức của dự án.
- Bảo toàn backend đang có. Nghiệm thu riêng nhãn pháp lý nếu cần hiển thị ngoài hai nhãn hiện tại. Không dùng nhãn Toàn bộ làm căn cứ độc lập nếu nguồn chưa được xác minh.

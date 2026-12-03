# Thay đổi demo sau E3 V4

| Vị trí | Thay đổi |
|---|---|
| ChatTab.jsx | Rule-based mặc định và reset khi tạo cuộc trò chuyện mới. Lựa chọn Advanced RAG cũ được đưa về Rule-based, lịch sử cũ vẫn đọc được. |
| ChatTab.jsx | Provider chỉ hiện và được gửi cho RAG. Giữ Gemini và Cohere. |
| ChatTab.jsx | Timeout 60 giây cho POST và 5 giây cho health. Thông báo lỗi cố định, không in nội dung lỗi server. Thời gian đo tại trình duyệt, gồm I/O và đọc phản hồi. Enter hỗ trợ nhập tiếng Việt qua IME. |
| ChatTab.jsx | Hiển thị nguyên metadata nguồn của API. Nguồn internal/synthetic hiện dạng chữ, câu trả lời giữ căn cứ trong nội dung, văn bản dự phòng của tỉnh có nhãn riêng. |
| api.js, OverviewTab.jsx | Danh mục có timeout. Đếm quan hệ từ số mục nguồn trả về, đếm đơn vị cũ duy nhất theo định danh và hiển thị thẻ riêng. |
| App.css | Bố trí năm thẻ thống kê trên desktop và cho tiêu đề nguồn dài xuống dòng. |
| data.js, shared.jsx, AboutTab.jsx | Hiển thị riêng trạng thái quan hệ nếu API cung cấp, bổ sung phạm vi và phân biệt bộ VNAB với kho tri thức. |

Các số đếm lấy từ phần danh mục đã tải. Tổng văn bản dùng danh mục pháp lý lọc ở giao diện và nghị quyết cấp quốc gia dùng làm tham khảo. API hiện không cung cấp tổng chunks cho màn hình này. Backend directory đang quy mọi nhãn ngoài một phần về toàn bộ. Giao diện không thể khôi phục nhãn nguyên thủy từ payload đã mất thông tin.

## Chỉnh tối thiểu cho ESLint trong Phase 2

ChatTab chuyển đồng bộ draft sang cập nhật state theo thay đổi props, giữ focus prefill và dùng hàm timestamp cho handler. ExploreTab đặt lại phân trang khi khóa bộ lọc đổi. CountUp cập nhật nhánh giảm chuyển động ở frame tiếp theo. LookupTab gỡ export của helper chỉ dùng nội bộ. Lint và build PASS.

# Danh sách ảnh Chương 5

Chụp từ ứng dụng demo đang chạy. Dùng gợi ý công khai trong giao diện, sau khi kiểm tra nguồn. Không dùng dữ liệu formal. Ảnh RAG cần một lượt gọi được phê duyệt.

| PNG | Route | Thao tác và nội dung | Viewport | Caption |
|---|---|---|---|---|
| 05-02-tong-quan.png | #/tong-quan | Chờ danh mục, hiện bản đồ và các thẻ số liệu | 1440×900 | Tổng quan phạm vi và số liệu danh mục |
| 05-03-tra-cuu.png | #/tra-cuu | Tìm Bến Nghé, hiện tên cũ/mới, quan hệ và nguồn | 1440×900 | Tra cứu ánh xạ đơn vị hành chính |
| 05-04-kham-pha.png | #/kham-pha | Lọc tỉnh, mở chi tiết một đơn vị | 1440×900 | Khám phá danh mục theo tỉnh |
| 05-05-gioi-thieu.png | #/gioi-thieu | Hiện tên đề tài và mục Dữ liệu và công nghệ | 1440×900 | Phạm vi và công nghệ của hệ thống |
| 05-06-phuong-phap.png | #/hoi-dap | Mở tùy chọn, chọn Naive RAG, hiện menu provider | 1366×768 | Lựa chọn phương pháp và nhà cung cấp |
| 05-07-rule-based.png | #/hoi-dap | Phiên mới, gửi gợi ý công khai đã kiểm tra | 1440×900 | Phản hồi tra cứu Rule-based |
| 05-08-rag.png | #/hoi-dap | Chọn RAG và chạy gợi ý sau khi được cấp quyền, hiện câu trả lời thật | 1440×900 | Phản hồi hỏi đáp bằng RAG |
| 05-09-nguon-ky-thuat.png | #/hoi-dap | Mở chi tiết kỹ thuật, hiện metadata và thời gian tại trình duyệt | 1440×900 | Nguồn phản hồi và chi tiết kỹ thuật |
| 05-10-lich-su.png | #/hoi-dap | Tạo hai hội thoại bằng ví dụ công khai rồi mở lịch sử | 1366×768 | Lịch sử hỏi đáp lưu tại trình duyệt |
| 05-11-mobile.png | #/hoi-dap | Dùng DevTools Device Mode, hiện input và câu trả lời | 390×844 | Giao diện hỏi đáp trên điện thoại |
| 05-12-loi.png | #/hoi-dap | Câu ngoài phạm vi hoặc ngắt kết nối backend demo | 1366×768 | Thông báo khi hệ thống không thể trả lời |

Hình 5.1 vẽ theo [kiến trúc thực tế](architecture_actual.md).

## Checklist trình duyệt và ảnh ưu tiên sau Phase 2

Mở Chrome/Edge thông thường. Health và dữ liệu đã PASS ở mức API. Các thao tác sau cần Vi xác nhận trên màn hình. Ảnh Tổng quan, Tra cứu và Rule-based đã có đầu vào xác minh để chụp sau khi kiểm tra giao diện. Chưa có ảnh được xác nhận đã chụp.

| PNG ưu tiên | URL | Thao tác và đầu vào đã xác minh | Kỳ vọng trong ảnh | Viewport | Caption |
|---|---|---|---|---|---|
| 05-02-tong-quan.png | http://127.0.0.1:5173/#/tong-quan | Chờ tải, chọn TP.HCM trên bản đồ | Bản đồ tám tỉnh/thành, số đơn vị mới và dòng ánh xạ có nhãn riêng | 1440×900 | Phạm vi và số liệu danh mục địa giới |
| 05-03-tra-cuu.png | http://127.0.0.1:5173/#/tra-cuu | Chọn TP.HCM, tìm Bến Nghé; tìm lại với Phường Sài Gòn để kiểm tra chiều ngược | Đơn vị cũ và mới, liên kết nghị quyết 1685/NQ-UBTVQH15. Chỉ diễn giải quan hệ theo căn cứ đã kiểm chứng | 1440×900 | Tra cứu địa giới trước và sau sắp xếp |
| 05-07-rule-based.png | http://127.0.0.1:5173/#/hoi-dap | Cuộc trò chuyện mới → TP.HCM → “Phường Bến Nghé trước sắp xếp nay thuộc phường nào?” | Rule-based, câu trả lời Phường Sài Gòn, metadata nguồn và chi tiết kỹ thuật | 1440×900 | Phản hồi tra cứu trực tiếp bằng Rule-based |

- [ ] Qua đủ năm trang; thử lọc tỉnh, mở chi tiết Khám phá và nhập chuỗi không có kết quả ở Tra cứu.
- [ ] Câu hỏi thứ hai: “Phường Sài Gòn được hình thành từ những đơn vị nào?”. Xác nhận nguồn có Bến Nghé. Dùng nút hỏi lại và sao chép, mở lại lịch sử, sau đó tạo cuộc trò chuyện mới; Rule-based trở lại mặc định.
- [ ] Gửi câu ngoài phạm vi đã xác minh “Bạn gợi ý một món ăn sáng được không?”. Xác nhận thông báo không có dữ liệu. Xác minh nút gửi bị vô hiệu khi nhập trống.
- [ ] Dùng DevTools mô phỏng mạng chậm để quan sát loading, chế độ Offline để quan sát lỗi. Dùng một phản hồi trì hoãn quá 60 giây của mock cục bộ nếu cần xác minh timeout. Không dừng database nghiên cứu để thử lỗi.
- [ ] Đổi kích thước 1440×900, 1366×768, 768×1024 và 390×844; kiểm tra không tràn ngang ngoài vùng bảng, thao tác được bằng Tab, nút Gửi và nguồn dễ đọc.
- [ ] Xác minh menu Naive/Modular và provider bằng thao tác mở menu. Chờ phê duyệt trước khi gửi câu hỏi RAG. Sau đó chụp các ảnh còn lại theo bảng trên.

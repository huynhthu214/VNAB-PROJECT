# Task 11 — thống kê ứng viên và kiểm leakage

Chỉ công bố số liệu tổng hợp. Câu hỏi, gold, context, manifest ID, review và checksum cấp file test nằm trong thư mục của Vi ngoài repository. Phiên này chưa duyệt hoặc chạy dự đoán trên test.

| Phạm vi | Full QA pending | MRC có span | Nhóm đang dùng / nhóm giữ riêng | Có căn cứ khoản | Context pháp lý / mapping |
|---|---:|---:|---:|---:|---:|
| Test chính | 76 | 29 | 38 / 40 | 45 | 29 / 47 |
| Challenge | 24 | 0 | 12 / 12 | 19 | 0 / 24 |

| Tỉnh/thành | Chính | Challenge |
|---|---:|---:|
| TP.HCM | 10 | 4 |
| Đồng Nai | 10 | 2 |
| Tây Ninh | 8 | 4 |
| Cần Thơ | 10 | 2 |
| Vĩnh Long | 10 | 4 |
| Đồng Tháp | 10 | 2 |
| An Giang | 10 | 2 |
| Cà Mau | 8 | 4 |

Test chính có T1 **23**, T5 **27**, T6 **20**, T7 không dấu **6**. Challenge có T2 **7**, T4 **5**, T5 **10**, T6 **2**. Hai mẫu challenge tiềm năng thiếu căn cứ cho toàn bộ quan hệ một phần nên bị bỏ trong bước chọn. Các câu đảo chiều và đếm có thể dùng context mapping kèm tọa độ đoạn pháp lý. Challenge dùng Full QA vì đáp án chính thức đang ở dạng tổng hợp. Chưa chọn T8 vì cần xác nhận phạm vi, ứng viên trùng tên và mọi nhóm liên quan mà vẫn giữ test chính, challenge và train/dev tách biệt.

## Kiểm lại

- **PASS** cho đọc lại hai bản xuất, checksums, review/manifest theo ID và hash, Full QA, MRC v1.1, span Unicode và trạng thái pending. Kiểm đối chiếu với Full QA đã phát hành và projection MRC train/dev. Không thấy trùng ID nhóm, thực thể theo ID, mapping, câu chuẩn hóa, context chuẩn hóa hoặc đoạn pháp lý trùng/chồng lấn với train/dev và giữa hai pool trong bản được giữ.
- So cả hai bộ matrix, pilot cũ và câu batch chưa khớp. Hai pool có 0 câu khớp chính xác sau chuẩn hóa và 0 tín hiệu gần trùng theo Jaccard tập token với ngưỡng 0,82. Phép dò là sàng lọc chuỗi, không chứng minh độc lập về nội dung.
- **Test chính:** không có lượt lịch sử được gắn tín hiệu tên vào nhóm giữ riêng trong lượt kiểm này. **Challenge:** có tín hiệu nhóm lịch sử. Số lượt có thể lặp giữa nguồn gồm offical 175, Cohere 190, batch unmatched 172, pilot v1 7, pilot v2 16 và bản tách theo tỉnh của pilot v2 16. Cần báo kết quả challenge riêng.
- Đối chiếu riêng các mapping thật sự dùng trong câu ứng viên với tập mapping có thể khớp đã trích từ lịch sử. Test chính có 0 lượt. Challenge có offical 63, Cohere 71, batch unmatched 40, pilot v1 1, pilot v2 5 và bản tách theo tỉnh 5. Đây là dấu hiệu cần kiểm chứng theo ngữ cảnh, không phải số câu trùng được xác nhận.
- Rà bổ sung trường `source_case` của các lượt chưa nhận diện không ghép được nhóm nào mới. **110 lượt vẫn chưa giải quyết được**. Hai ledger lịch sử khác nhau, phép dò tên không hiểu ngữ nghĩa, và số liệu chưa đủ để kết luận độc lập hoàn toàn. Câu ứng viên dùng các mẫu diễn đạt mới nhưng vẫn cần Vi rà độ tự nhiên, đáp án và phạm vi. Chỉ chỉnh mẫu vì lý do dữ liệu hay tiêu chí đã chốt, không dựa vào dự đoán của mô hình.

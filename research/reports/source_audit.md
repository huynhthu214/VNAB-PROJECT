# Kiểm kê và xuất nguồn v1.0

Ngày snapshot 26/11/2026, giờ Việt Nam. Bản nguồn được nhận diện bằng SHA-256 `0704e5ac1c30ad7787379b408c0e87c2850a2574931b78795aefb1cbbcf5b4dc`. [Manifest](../data/raw/source_manifest.json) ghi hash từng nguồn, script và CSV xuất. [Cấu trúc nguồn](source_structure.json) ghi tên sheet, header theo cột, số dòng có giá trị sau dòng header đầu tiên và metadata TXT. Cách đếm này cũng áp dụng cho các sheet phụ như Dashboard và HuongDan.

## Kết quả nguồn

- 8 workbook, 2.487 dòng `XaPhuong`, 19 dòng `Tinh`, 9 tệp nghị quyết. Giữ toàn bộ dòng; không loại hoặc hợp nhất dòng nguồn. Khớp các mốc Task 01 và số đối chiếu v4 ở TP.HCM gồm 493 dòng, 395 toàn bộ và 98 một phần. Tổng 854 mã mới phân biệt trong từng tỉnh theo `Sheet1` khớp số 854 đơn vị mới trong v4. Kho 3.263 chunk của v4 là số liệu lịch sử. Kiểm kê DB và chunk hiện tại là NOT RUN.
- Nối được 2.486 dòng. Có 2.375 ID cũ và 853 ID mới trên phần đã nối, 102 đơn vị cũ có nhiều đích và 819 đơn vị mới có nhiều nguồn. Đây là thống kê các workbook được cung cấp, chỉ phản ánh các đơn vị có mặt trong bảng nguồn.
- Nhãn chuẩn hóa gồm 2.247 `toan_bo`, 213 `mot_phan`, 26 `khong_sap_xep`, 1 `chuyen_doi`, 0 `unknown`. Nhãn gốc từ cả hai sheet được giữ trong CSV. Có 9 mã văn bản và 8 URL phân biệt trên hai bảng mapping. Văn bản 202 có hai URL được ghi trong `source_urls`. Một số mã nghị quyết dùng chung URL trang tổng hợp.
- Tất cả TXT đọc được bằng UTF-8, có dấu hiệu Điều 1–3. Bảy TXT thiếu mã nghị quyết trong phần đầu; mã dùng để nối được lấy theo tên file và đối chiếu với mã trong workbook. Trình phân tích ghi các dấu hiệu khoản/điểm theo dòng để dò văn bản. Số dấu hiệu có thể bị ảnh hưởng bởi ngắt dòng hoặc đầu trang. Toàn văn trong CSV giữ nguyên nội dung TXT sau giải mã. `legal_original` mô tả nguồn văn bản, còn việc xác minh bản chuẩn và trích span thuộc bước kiểm duyệt.

## Các dòng cần xem lại

- TP.HCM `XaPhuong!494` ghi Huyện Côn Đảo → Đặc khu Côn Đảo. `Sheet1!326` thiếu tên đơn vị cũ. Dòng `XaPhuong!494` vẫn có mapping ID và xuất nguyên nội dung nguồn. Tỉnh cũ, mã mới và hai ID đơn vị để trống; mã thứ 854 vẫn được tính trong kiểm kê `Sheet1`. Không có nối bằng số dòng hoặc chọn theo tỉnh/huyện gần đúng.
- Tây Ninh `XaPhuong!36` nối được với `Sheet1!36`, nơi ghi Tỉnh Tiền Giang (82) → Tỉnh Tây Ninh. Cặp này vắng trong `Tinh` của workbook Tây Ninh. Giá trị có nguồn được giữ, đánh dấu kiểm tra cặp tỉnh và chưa dùng làm mẫu đã duyệt.
- An Giang `XaPhuong!299` giữ nguyên nhãn dài về Thổ Châu và gắn `chuyen_doi`, `pending`. Các trường địa phương lấy từ dữ liệu đã nối. Cần đối chiếu nghị quyết trước khi dùng làm mẫu QA.
- Trong 124 điểm so sánh nhãn cần xem, 98 là nhãn chi tiết TP.HCM `Tách — một phần` hoặc `Tách — nhập chủ yếu` so với `một phần`; 26 là `Giữ nguyên` so với `không sắp xếp`. Danh sách còn có 981 lượt dòng tên cũ ở nhiều tỉnh/huyện và 380 lượt dòng tên mới ở nhiều tỉnh. Trùng tên là tín hiệu định danh, không tự động là lỗi dữ liệu. Không thấy khóa quan hệ lặp hoặc cặp tỉnh lặp theo quy tắc kiểm kê.

## Quy ước và tái lập

- Ghép 1:1 theo tên cũ, huyện cũ, tên mới và tỉnh mới trong từng workbook. Chuẩn hóa Unicode NFC, chữ hoa/thường, khoảng trắng; chuẩn hóa tên tỉnh dùng cho so sánh bỏ mã số hậu tố và nhận dạng hai cách viết TP.HCM. Lưu nguyên ô nguồn và số dòng Excel. Khi có nhiều ứng viên hoặc thiếu khóa, ghi vấn đề và để trống trường từ sheet đối chiếu.
- ID mapping theo namespace và vị trí nguồn. ID đơn vị cũ theo tỉnh, huyện và tên; ID mới theo tỉnh và mã mới. ID ổn định với cùng snapshot. Chèn hoặc dời dòng nguồn có thể làm đổi ID mapping. Các ID nghiên cứu có namespace riêng, không đại diện cho khóa DB.
- Ô CSV rỗng biểu thị dữ liệu thiếu. Giữ ghi chú nguồn, bao gồm các ghi chú “Khoản” trong workbook. Chưa xác minh cặp dòng–điều khoản bằng văn bản chuẩn, nên toàn bộ `article_no`, `clause_no`, `point_no` để trống. Tất cả dòng mapping là `pending`. `source_review_status` giữ trạng thái trong workbook.
- Dùng CSV UTF-8 thay cho XLSX vì môi trường chưa có openpyxl. Lần chạy lại với cùng đầu vào giữ nguyên mọi byte; nếu có thay đổi, dùng thư mục đầu ra mới và tăng phiên bản. Dùng `--source-dir` để đọc bản sao nguồn và `--output-dir` cho phiên bản mới. Các tên đường dẫn nguồn trong CSV biểu thị vị trí logic của bộ nguồn trong repo.

```powershell
python -B research/scripts/inventory_sources.py --help
python -B research/scripts/export_sources.py --help
python -B research/scripts/inventory_sources.py
python -B research/scripts/export_sources.py --snapshot-date 2026-11-26
```

Đã chạy fixture trong bộ nhớ cho CSV có dấu phẩy, dấu ngoặc kép và xuống dòng, đọc dòng Excel không liên tiếp và giữ mã có số 0 đầu, cùng kiểm tra từ chối chọn khi khóa nối có nhiều ứng viên. Đã chạy hai script hai lần trên nguồn thật, so SHA-256 đầu ra, đối chiếu manifest, đọc lại CSV và kiểm tra ID, số dòng, truy vết nguồn và toàn văn. Các kiểm tra này PASS. Đối chiếu DB, pháp lý từng mapping và smoke test QA/MRC là NOT RUN.

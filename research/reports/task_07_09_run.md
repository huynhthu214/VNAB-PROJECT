# Task 07–09 trên dữ liệu thật

## Trạng thái bàn giao

Import pilot v1 từ CSV riêng sau khi Vi xác nhận. Check-only và import thật đều đạt, gồm 15 verified và 3 pending. Quy trình kiểm chứng có hỗ trợ AI và được Vi xác nhận. 14 mẫu MRC giống từng byte với 14 ứng viên ban đầu. [MRC đã duyệt](../data/pilot/approved_v1/mrc_sample.jsonl) · [QA đã duyệt](../data/pilot/approved_v1/qa_sample.jsonl) · [SHA-256](../data/pilot/approved_v1/checksums.sha256)

Các file riêng gồm bản sao proposal gộp và `reservation_approved_v1.json`. Bản khóa có phiên bản xác nhận v1 và thời điểm ghi UTC+7. Xác nhận 40 chính, 12 challenge, 52 ID phân biệt thuộc manifest hiện tại, đúng fingerprint. Kiểm overlap cả pilot đã duyệt và pilot v1.1 đạt. Danh sách riêng nằm ngoài repo. 

## Review và split thử

[CSV review hàng loạt](../data/candidates/v1/dataset_review.csv) có 240 dòng. 100 dòng đầu là P0, tương ứng 100 QA pháp lý có span, 100 nhóm và đủ tám tỉnh/thành. Tổng có 156 P0, 55 P1, 29 P2. Thứ tự theo mức ưu tiên rồi theo group, context và mapping. [CSV sáu mẫu pending](../data/pilot/v1.1/pilot_review_pending_six.csv) có ba mẫu sửa và ba mẫu Cà Mau mới. Khi duyệt sáu dòng này, truyền `--qa research/data/pilot/v1.1/qa_sample_candidates.jsonl` và dùng output riêng.

[Preview thống kê](../data/candidates/v1/candidate_preview.json) ghi 176 khối liên kết, lớn nhất 6 QA. Có 47 mapping xuất hiện ở câu xuôi và đảo chiều. Không phát hiện cặp đoạn pháp lý trùng hoặc chồng lấn trong 156 MRC và không có khối liên kết bị cắt. Train thử 190 QA/125 MRC, dev thử 50 QA/31 MRC. Dev thử có đủ tám tỉnh nhưng số mẫu theo tỉnh chưa đều. Sau khi review, kiểm lại kết quả trên phần verified.

Kiểm hash 17 nguồn của snapshot, schema, span, provenance, câu trùng sau gấp dấu, nhóm, reservation, CSV review theo ID/hash, checksum pilot và fixture đóng gói đều PASS. Đã chạy `lock_reservation.py`, `prepare_dataset.py generate --limit 240`, `validate_pilot.py` đối với pilot đã duyệt và batch ứng viên, cùng `test_prepare_dataset.py -v`. Lần ghi file khóa đầu tiên trong sandbox bị từ chối; chạy lại với quyền ghi ngoài workspace đã PASS. **NOT RUN** cho import review hàng loạt, phát hành train/dev, ZIP chính thức và smoke test tokenizer/batch của Thư.

## Lệnh sau khi Vi duyệt hàng loạt

Lưu một bản của `dataset_review.csv` đã điền hai cột review. Dùng đường dẫn bản đó khi được hỏi và điền thời điểm thực tế có múi giờ. Có thể để trống các dòng chưa xem. Sau check-only, import thành output mới để giữ nguyên dữ liệu ứng viên. Dừng nếu bất kỳ lệnh nào trả lỗi.

```powershell
$locked = '../VNAB-RESEARCH-PRIVATE/test_reservation/reservation_approved_v1.json'
$filled = Read-Host 'Đường dẫn CSV đã duyệt'
$reviewer = Read-Host 'Tên người duyệt và phương pháp nếu có'
$reviewedAt = Read-Host 'Thời điểm duyệt ISO 8601 kèm múi giờ'
$qa = 'research/data/candidates/v1/qa_candidates.jsonl'
$reviewed = 'research/data/candidates/v1/qa_reviewed.jsonl'
$pilot = 'research/data/pilot/approved_v1/qa_sample.jsonl'

python -B research/scripts/import_pilot_review.py --qa $qa --review-csv $filled --reviewer $reviewer --reviewed-at $reviewedAt --output $reviewed --check-only
if ($LASTEXITCODE -ne 0) { throw 'Review CSV không hợp lệ' }
python -B research/scripts/import_pilot_review.py --qa $qa --review-csv $filled --reviewer $reviewer --reviewed-at $reviewedAt --output $reviewed
if ($LASTEXITCODE -ne 0) { throw 'Import review thất bại' }
python -B research/scripts/prepare_dataset.py package --reservation $locked --reviewed $pilot $reviewed --output-dir research/handoff/v1.0 --version v1.0
if ($LASTEXITCODE -ne 0) { throw 'Gói train/dev chưa đạt nghiệm thu' }
```

Lệnh package dùng mẫu verified, bỏ trùng theo câu chuẩn hóa khi nội dung tương thích, báo lỗi nếu đáp án xung đột và giữ liên kết group/evidence. Gói gồm QA/MRC train/dev, schema, README, thống kê, validation, manifest train/dev và checksum. Nếu MRC ở một tập rỗng, package trả lỗi trước ghi gói và tiếp tục dùng pilot đã duyệt để thử pipeline. Pilot đã dùng để kiểm tra hoặc điều chỉnh pipeline phải được mô tả là dữ liệu phát triển.

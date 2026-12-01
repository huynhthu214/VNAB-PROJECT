# Chuẩn bị Task 07–09

## Pilot v1.1

Đối chiếu TXT cục bộ cho sáu khoản Điều 1. Xã Thái Bình có một phần vào Châu Thành ở khoản 78 và phần còn lại vào Tân Ninh ở khoản 87. Xã Chà Là có một phần vào Cầu Khởi ở khoản 63 và phần còn lại vào Ninh Thạnh ở khoản 89. Hai Phường 17 nằm ở Bình Thạnh và Gò Vấp, dẫn tới Gia Định ở khoản 42 và Gò Vấp ở khoản 49. Mẫu làm rõ giữ cả hai nhóm và tách danh sách ứng viên trong `provenance.evidence.candidate_entities` khỏi trường gold. Ba mẫu lưu hai đoạn TXT nguyên văn, vị trí và SHA-256 dưới `provenance.evidence.segments`. Schema giữ nguyên, không có span cho ba mẫu nhiều đoạn. [Nghị quyết 1682](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-quyet-so-1682-nq-ubtvqh15-sap-xep-cac-dvhc-cap-xa-cua-tinh-tay-ninh-nam-2025-119250616210257367.htm) · [Nghị quyết 1685](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-quyet-so-1685-nq-ubtvqh15-sap-xep-cac-dvhc-cap-xa-cua-thanh-pho-ho-chi-minh-nam-2025-119250616211341304.htm)

Ba câu Cà Mau mới dẫn Điều 1, khoản 22, 46 và 2. Trình dò chuẩn hóa NFC trong bộ nhớ, quy chiếu vị trí về TXT và kiểm chính xác đoạn cắt và offset trên nguyên văn. Câu hỏi mới bỏ mã hành chính khỏi cách diễn đạt, giữ dữ kiện nguồn trong provenance. Ba câu thuộc ba nhóm khác nhau. Kiểm hồi quy 14 MRC cũ giữ nguyên byte.

Giữ v1 tại các đường dẫn cũ và lưu ứng viên tại `research/data/pilot/v1.1`. Tệp suggested của Vi chưa xuất hiện ở các thư mục đã kiểm. Hai bảng review đều trống quyết định trong repository. Bản đề xuất AI chỉ có thể được import sau khi Vi xác nhận. Có thể duyệt sớm trên CSV gốc và xuất MRC đã duyệt bằng lệnh dưới, trong khi ba mẫu đổi nội dung và ba mẫu Cà Mau chờ kiểm tra riêng. Nếu áp dụng review v1 cho v1.1, chỉ chuyển các quyết định có ID và hash không đổi. Ba dòng sửa phải đi qua review mới.

## Challenge proposal

Giữ 40 nhóm test chính. Đề xuất thêm 12 challenge ở cả tám tỉnh, gồm 121 quan hệ, trong đó 56 một phần. Có 10 nhóm nhiều đích, 10 nhóm có một phần, 12 nhóm nhiều nguồn và 12 nhóm có tín hiệu trùng tên. Hai nhóm qua bộ lọc mà không có tín hiệu lịch sử và đã được chọn cả hai. Mười nhóm có tín hiệu lịch sử cần báo kết quả challenge riêng. Bộ chính và challenge cùng được loại trước khi sinh train/dev. Sàng lọc pilot v1.1 không phát hiện trùng group ID hoặc tên đầy đủ theo quy tắc hiện tại. Danh sách nằm ở `%TEMP%\vnab-v1-challenge-reservation-proposal.json`. Chuyển sang thư mục riêng lâu dài khi chốt.

## Lệnh đã chạy

```powershell
$main = Join-Path (Split-Path (Get-Location)) 'VNAB-RESEARCH-PRIVATE/test_reservation/reservation_proposal_v1.json'
$proposal = Join-Path $env:TEMP 'vnab-v1-challenge-reservation-proposal.json'
$qa = 'research/data/pilot/v1.1/qa_sample_candidates.jsonl'
$mrc = 'research/data/pilot/v1.1/mrc_sample_candidates.jsonl'
python -B research/scripts/test_prepare_dataset.py -v
python -B research/scripts/validate_pilot.py --reservation $main
python -B research/scripts/prepare_pilot_update.py --reservation $main
python -B research/scripts/propose_challenge.py --main $main --private-output $proposal
python -B research/scripts/validate_pilot.py --reservation $proposal --qa $qa --mrc $mrc
python -B research/scripts/import_pilot_review.py --qa $qa --review-csv research/data/pilot/v1.1/pilot_review.csv --reviewer fixture --reviewed-at 2026-11-26T00:00:00+07:00 --output research/data/pilot/v1.1/qa_reviewed.jsonl --check-only
```

Đã thử gọi `prepare_dataset.py generate` với trạng thái proposed. Lệnh trả lỗi đúng thiết kế và không tạo đầu ra. Test fixture PASS, kiểm schema/span/review trên dữ liệu v1.1 PASS. Import quyết định thật, xuất pilot đã duyệt, chạy tạo train/dev, đóng gói thật và tokenizer/batch là NOT RUN.

## Lệnh sau khi Vi xác nhận

Với CSV duyệt các mẫu gốc, kiểm và import bằng `import_pilot_review.py` như quy trình trước. Sau đó xuất riêng các mẫu đã duyệt. Dùng proposal gộp để kiểm cả hai phần giữ riêng trong khi chờ khóa chính thức.

```powershell
python -B research/scripts/export_reviewed_pilot.py --reviewed research/data/pilot/qa_sample_reviewed.jsonl --reservation $proposal --output-dir research/data/pilot/approved_v1
```

Sau khi Vi chốt, lưu một bản bên ngoài repo với `status=approved`, đúng `main_group_ids`, `challenge_group_ids`, danh sách hợp `group_ids` và fingerprint hiện tại. Đặt đường dẫn đó vào `$approved` trước khi chạy.

```powershell
python -B research/scripts/prepare_dataset.py generate --reservation $approved --output-dir research/data/candidates/v1 --limit 240
python -B research/scripts/import_pilot_review.py --qa research/data/candidates/v1/qa_candidates.jsonl --review-csv $filled --reviewer $reviewer --reviewed-at $reviewedAt --output research/data/candidates/v1/qa_reviewed.jsonl --check-only
python -B research/scripts/import_pilot_review.py --qa research/data/candidates/v1/qa_candidates.jsonl --review-csv $filled --reviewer $reviewer --reviewed-at $reviewedAt --output research/data/candidates/v1/qa_reviewed.jsonl
python -B research/scripts/prepare_dataset.py package --reservation $approved --reviewed research/data/candidates/v1/qa_reviewed.jsonl --output-dir research/handoff/v1.0 --version v1.0
```

`$filled` là CSV đã điền quyết định, `$reviewer` là người duyệt và `$reviewedAt` là thời điểm ISO 8601 có múi giờ. Bộ sinh tự động hỗ trợ T1–T7. Có thể thêm JSONL QA đã duyệt của pilot sau cờ `--reviewed` để có các mẫu T8 đã kiểm riêng. Bộ chia giữ chung nhóm, thực thể định danh, câu/context trùng sau chuẩn hóa và khoảng trích pháp lý chồng lấn. Handoff ghi số mẫu, seed, hash nguồn và checksum đầu ra. Nếu một tập MRC rỗng, nhật ký ghi rõ tập đó.

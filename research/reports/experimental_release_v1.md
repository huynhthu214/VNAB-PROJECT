# Phát hành dữ liệu thực nghiệm v1.0

Hai gói đã được ghi, đọc lại và kiểm checksum. [Pilot v1.1](../handoff/pilot-v1.1/vnab-pilot-v1.1.zip) · [Dataset v1.0](../handoff/v1.0/vnab-dataset-v1.0.zip) · [SHA-256 ZIP](handoff_archives.sha256)

## Review và cách ly

- Check-only cả hai CSV riêng, sau đó đối chiếu sáu mẫu bổ sung theo ID đầy đủ và hash. Ba mẫu Cà Mau và ba P0 giữ nguyên đều có approve. Import sáu dòng, xuất pilot 16/4 và kiểm ZIP trước khi import cả batch.
- Import thêm ba mẫu QA sửa và ba mẫu Cà Mau từ CSV pilot v1.1. Batch import 228 approve, 2 revise, 10 reject. Audit `review` ghi thời điểm xác nhận thực tế UTC+7 và người duyệt là Vi, với phương pháp kiểm chứng có AI hỗ trợ. 82 QA mapping trong batch được giữ ở Full QA, căn cứ do Vi xác nhận giữ trong `reviewer_note`. Nội dung và hash Full QA đã duyệt được giữ nguyên.
- Rank 235 và 239 dùng hai mapping Hòa Hiệp và Bình Châu. Điều 1 khoản 164 ghi cả hai không thực hiện sắp xếp, cùng Thới Hòa, Long Sơn và Thạnh An. Cả năm dòng self-mapping gán `toan_bo` trong snapshot. [Danh sách vấn đề phát hành](data_issues_release_v1.csv) ghi vị trí nguồn, checksum TXT và đề xuất nhãn dẫn xuất `khong_sap_xep`. Khóa bằng cả tên và huyện để phân biệt Thanh An ở Dầu Tiếng với Thạnh An ở Cần Giờ. Bộ sinh lần sau cách ly các group có mapping này.
- Ranks 2, 3, 4, 6, 7, 9, 11, 51, 67, 72 khớp mapping, đáp án, offset, đoạn bằng chứng và khoản của pilot đã duyệt. Mười mẫu đã loại vì dư thừa. Hợp nhất bỏ thêm 20 bản lặp theo ID/hash giữa pilot đã đóng gói và các nguồn review, gồm ba P0 chung với batch. Không phát hiện bản lặp bổ sung theo câu chuẩn hóa hoặc tổ hợp mapping, đáp án và context.

## Chia và validation

Manifest pilot giữ 16 train và 4 dev. Khi mở rộng, gắn cả khối liên kết của các mẫu pilot vào split đã phát hành, tương ứng 54 QA train và 12 QA dev bị ràng buộc trước khi chia phần còn lại. Gói cuối có 199 QA/126 MRC train và 50 QA/37 MRC dev. Các MRC đều là T1 với context pháp lý. Tập train có 137 group ID chính, dev có 39. Bao gồm cả group liên quan khi kiểm overlap câu làm rõ.

Schema Full QA, MRC v1.1, metadata theo ID, span Unicode, hash audit review, provenance, checksum nguồn, manifest pilot, overlap nhóm/thực thể/mapping/bằng chứng, reservation và ZIP đều PASS. Thử đưa một cầu nối giả giữa hai split pilot, pipeline trả lỗi như thiết kế. Tokenizer, batch và huấn luyện là NOT RUN. Test chính và challenge được giữ ngoài gói và cần báo kết quả riêng.

[Validation report](../handoff/v1.0/validation_report.json) · [Thống kê theo tỉnh, type, origin và group ID](../handoff/v1.0/dataset_statistics.json) · [Data card](../handoff/v1.0/data_card.md) · [README](../handoff/v1.0/README.md) · [Changelog](../handoff/v1.0/CHANGELOG.md)

## Lệnh thực thi

Đã chạy `import_pilot_review.py --check-only` rồi import thật với hai CSV riêng và CSV sáu mẫu ghép theo ID/hash. Dùng các artifact đã import để tái lập hai gói từ gốc repository.

```powershell
$locked = '../VNAB-RESEARCH-PRIVATE/test_reservation/reservation_approved_v1.json'
python -B research/scripts/pilot_handoff.py package --reservation $locked --reviewed-additional research/data/pilot/metadata_v1.1/qa_additional_reviewed.jsonl --output-dir research/handoff/pilot-v1.1
python -B research/scripts/release_experimental.py --reservation $locked
python -B research/scripts/test_prepare_dataset.py -v
git diff --check
```

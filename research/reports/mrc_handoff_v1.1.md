# MRC v1.1 và gói pilot

MRC v1.1 giữ bốn trường phẳng SQuAD hiện tại `id`, `question`, `context`, `answers`. Tám trường bổ sung và bắt buộc là `group_id`, `province`, `type`, `source_doc`, `article_clause`, `context_origin`, `answerable`, `review_status`. Cả tám giá trị phải trùng Full QA có cùng ID. Schema cũ vẫn dùng được cho bản ghi v1. Với bộ kiểm schema v1 nghiêm ngặt, cần dùng schema mới hoặc chiếu về các trường cũ. Trường `answers` của v1.1 giữ nguyên cấu trúc. [Schema MRC v1.1](../schema/mrc.v1.1.schema.json)

Các bản MRC thêm metadata nằm trong [thư mục metadata_v1.1](../data/pilot/metadata_v1.1/). Kiểm hồi quy qua 14 MRC đã duyệt, 17 MRC pilot v1.1 và 156 MRC batch. So đúng ID, câu hỏi, context, text và offset trong từng record. Full QA, audit, hash review, snapshot và reservation được giữ ở đường dẫn cũ. Không sinh lại 240 QA.

Thư có thể dùng MRC với `load_dataset("json", data_files=...)`. Offset là chỉ số Unicode của Python từ 0 trên context gốc. Thư dự kiến ưu tiên `nguyenvulebinh/vi-mrc-base` và dự phòng `deepset/xlm-roberta-base-squad2`, dùng `AutoTokenizer(..., use_fast=True)`. Phiên này không tải checkpoint, tokenize hay huấn luyện.

## Sáu mẫu chờ duyệt

[CSV review](../data/pilot/metadata_v1.1/pilot_additional_review.csv) · [Full QA](../data/pilot/metadata_v1.1/qa_additional_candidates.jsonl) · [MRC](../data/pilot/metadata_v1.1/mrc_additional_candidates.jsonl)

Ba câu Cà Mau lấy đúng từ pilot v1.1. Ba câu P0 lấy theo thứ tự review, ưu tiên ba tỉnh khác nhau và kiểm sự tách biệt với 17 mẫu đã đưa vào pool. Chia thử cả 20 mẫu thành 16 train và 4 dev. Có 20 khối riêng sau khi nối group, thực thể old/new, mapping, câu/context chuẩn hóa và các khoảng bằng chứng trùng hoặc chồng lấn. Validator đã kiểm ID, span, metadata và cả 52 nhóm giữ riêng. Kết quả thử chỉ lưu số liệu tổng hợp.

## Lệnh xuất sau khi Vi duyệt

Từ gốc repo, lưu bản CSV đã điền `approve` cho sáu dòng, với các ô khác giữ nguyên và file ở UTF-8. Lệnh package yêu cầu cả sáu mẫu đúng ID/hash được duyệt. Nếu mẫu có quyết định revise hoặc reject, cần chốt cách thay mẫu trước khi xuất gói đủ 20.

```powershell
$locked = '../VNAB-RESEARCH-PRIVATE/test_reservation/reservation_approved_v1.json'
$staging = 'research/data/pilot/metadata_v1.1'
$filled = Read-Host 'Đường dẫn CSV đã duyệt'
$reviewer = Read-Host 'Tên người duyệt'
$reviewedAt = Read-Host 'Thời điểm duyệt ISO 8601 kèm múi giờ'
$reviewed = "$staging/qa_additional_reviewed.jsonl"

python -B research/scripts/import_pilot_review.py --qa "$staging/qa_additional_candidates.jsonl" --review-csv $filled --reviewer $reviewer --reviewed-at $reviewedAt --output $reviewed --check-only
if ($LASTEXITCODE -ne 0) { throw 'CSV không hợp lệ' }
python -B research/scripts/import_pilot_review.py --qa "$staging/qa_additional_candidates.jsonl" --review-csv $filled --reviewer $reviewer --reviewed-at $reviewedAt --output $reviewed
if ($LASTEXITCODE -ne 0) { throw 'Import review thất bại' }
python -B research/scripts/pilot_handoff.py package --reservation $locked --reviewed-additional $reviewed --output-dir research/handoff/pilot-v1.1
if ($LASTEXITCODE -ne 0) { throw 'Pilot chưa đạt nghiệm thu' }
```

ZIP sẽ nằm tại `research/handoff/pilot-v1.1/vnab-pilot-v1.1.zip`. Hai cặp Full QA và MRC dùng cùng ID và split. Gói có hai schema, manifest ID/group/split/hash, validation report, checksum và README. Pilot phục vụ smoke test. Mẫu đã dùng huấn luyện hoặc điều chỉnh pipeline phải được giữ ngoài tập đánh giá độc lập.

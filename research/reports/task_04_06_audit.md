# Legacy, nhóm quan hệ và pilot ứng viên

## Task 04

Đọc từ snapshot nguồn v1.0 sau khi kiểm SHA-256 từng CSV xuất, rồi nhập 16 XLSX benchmark. Hai JSONL giữ nguyên câu hỏi, ID, nhãn kỳ vọng và provenance từng ô nguồn. So theo tỉnh và ID để liệt kê khác biệt, so cả ID và nguyên câu hỏi để quy chiếu batch. Chỉ lấy trường input và nhãn kỳ vọng lịch sử, bỏ trường câu trả lời do hệ thống trả về.

| Kiểm kê | Số thực |
|---|---:|
| Dòng `offical_test` / bản Cohere | 588 / 588 |
| ID kèm câu hỏi khác nhau trên phần chung | 327 |
| ID chỉ có trong một bản, gộp hai phía | 8 |
| Lượt pilot XLSX nhập riêng | 150 |
| CSV pilot bổ sung / câu chưa có trong các tập đã nhập | 3 / 1 |
| Batch artifact có câu hỏi đã so | 838 |
| Lượt khớp riêng `offical_test` / riêng bản Cohere / cả hai | 12.428 / 2.980 / 12.464 |
| Lượt không khớp chính xác theo ID + câu / khóa không khớp duy nhất | 14.665 / 685 |

Phạm vi batch gồm các workbook `results*.xlsx` và JSONL trong hai cây kết quả. Tổng lượt có thể gồm bản tạm, thử nghiệm rút gọn và bản chạy lại. Trong chín XLSX ở `official_batch_m3_thr0.5`, có 352 lượt khớp riêng `offical_test`, 260 khớp cả hai, 0 khớp riêng Cohere và 0 chưa khớp. Điều này xác nhận phiên bản câu hỏi cho các lượt đã thấy ở thư mục đó. Cây `v2_cohere` có 1.485 lượt khớp riêng bản Cohere, 1.070 khớp cả hai và 1.463 chưa khớp. Chưa xác định đầy đủ batch chuẩn dùng để tính mọi bảng của v4. Những khóa unmatched được giữ riêng để sàng lọc leakage.

[Khác biệt từng ID](legacy_differences.csv) · [Kết quả từng artifact](legacy_batch_matches.csv) · [Hai tập và pilot cũ](../data/legacy)

## Task 06

Nhóm theo thành phần liên thông của đồ thị cấp xã với namespace old/new. SHA-256 theo danh sách nút sắp thứ tự tạo group ID. Cách ly Côn Đảo, Tây Ninh dòng 36 và Thổ Châu trước khi xây dựng. Các nhóm chạm dòng lỗi qua ID hoặc tên được giữ khỏi pilot và reservation. Các dòng không sắp xếp và các dòng một phần vẫn có thể thể hiện liên kết giữa thực thể; pilot chỉ dùng nhãn một phần khi hai sheet có cách ghi tương thích rõ.

| Kiểm kê nhóm | Số thực |
|---|---:|
| Nhóm / quan hệ đưa vào đồ thị / dòng cách ly | 762 / 2.484 / 3 |
| Kích thước theo số quan hệ, nhỏ nhất / trung vị / lớn nhất | 1 / 3 / 45 |
| Nhóm có một phần | 49 |
| Nhóm có tín hiệu tên từ matrix hoặc pilot cũ | 620 |
| Nhóm có tín hiệu tên khi tính cả batch unmatched | 684 |
| Lượt lịch sử có tín hiệu nhiều nhóm / chưa nhận diện | 1.740 / 110 |
| Lượt có cả tên cũ và tên mới cùng ánh xạ | 1.604 |
| Nhóm qua sàng lọc sơ bộ / đề xuất giữ riêng | 64 / 40 |

Lượt đa nhóm có thể đến từ thực thể trùng tên hoặc từ một câu thực sự hỏi nhiều nhóm. Tín hiệu cùng ánh xạ mới là ứng viên liên kết. Chưa duyệt danh tính, ngữ nghĩa và bằng chứng cho từng lượt. Đối chiếu thêm ba CSV pilot cho thấy một câu mới so với tập đã nhập, nhưng câu đó chỉ chạm một nhóm đã được bộ lọc lịch sử giữ lại. Nhóm lớn nhất ở TP.HCM có 30 nút cũ, 14 nút mới, 45 quan hệ gồm 26 quan hệ một phần. Giữ nguyên nhóm khi chia tập và loại câu đa nhóm nếu các nhóm thuộc nhiều tập.

Đề xuất riêng nằm ở `%TEMP%\vnab-v1-reservation-proposal.json` trên máy này. File có 40 nhóm, trạng thái `proposed`. Vi nên lưu một bản trong thư mục riêng dài hạn; có thể tái tạo bằng `--private-output <đường dẫn ngoài repo>`. Sau khi Vi chọn nhóm, lưu file duyệt riêng với `status=approved`, cùng `source_fingerprint_sha256` và danh sách `group_ids` đã chốt. Nếu nhóm thay đổi, kiểm lại toàn bộ pilot bằng danh sách được duyệt. Đề xuất sơ bộ chưa xác nhận độc lập trước các trường hợp thiếu provenance, alias chưa biết và đoạn bằng chứng của test tương lai. Danh sách ID đã đề xuất chỉ nằm trong file riêng; manifest repo dùng để kiểm đồ thị.

[Thống kê](group_summary.json) · [Manifest đồ thị](../data/groups/relation_groups.jsonl) · [Tín hiệu lịch sử](../data/groups/historical_group_signals.jsonl) · [Tín hiệu cùng quan hệ](legacy_relation_signals.jsonl)

## Task 05

18 mẫu Full QA pending gồm 14 T1, 1 T2, 1 T6, 1 làm rõ và 1 từ chối. Bộ chọn lấy tối đa hai mẫu pháp lý mỗi tỉnh. Bảy tỉnh có mẫu đạt bộ lọc; Cà Mau chưa có mẫu qua bộ lọc trong lần chạy này. Câu T2/T6 dùng mapping. Câu làm rõ ghi toàn bộ group ID liên quan trong provenance. Câu ngoài phạm vi dùng bảng phạm vi tỉnh của snapshot. Các mẫu này không đại diện đầy đủ các loại câu hỏi của bộ dữ liệu cuối.

Với mỗi mẫu extractive, script chọn đúng văn bản theo mã trong dòng mapping và tìm khoản nằm trong Điều 1. Mẫu phải có tên cũ trong phần mô tả sắp xếp toàn bộ và tên mới ở vị trí đích của chính khoản đó. Nếu có nhiều đoạn phù hợp, bỏ mẫu. Giữ context là một slice nguyên văn của TXT, ghi offset bắt đầu/kết thúc và checksum nguồn. `article_clause` là số nhận diện từ văn bản. Vi vẫn cần duyệt quan hệ trong ngữ cảnh, địa phương và chất lượng bản TXT. QA giữ mô tả liên kết; MRC chỉ chiếu các mẫu có span liên tục sang SQuAD.

CSV review có UTF-8 BOM. Vi điền hai cột `review_decision` và `reviewer_note`. `approve` áp dụng duyệt của người kiểm, `reject` loại, `revise` giữ pending và lưu ghi chú. Khi nội dung thay đổi, xuất lại hàng và duyệt theo hash mới. Import xác minh ID, hash và các ô hiển thị để phát hiện thay đổi ngoài hai cột review.

[Full QA schema](../schema/qa.schema.json) · [MRC schema](../schema/mrc.schema.json) · [CSV review](../data/pilot/pilot_review.csv) · [QA ứng viên](../data/pilot/qa_sample_candidates.jsonl) · [MRC ứng viên](../data/pilot/mrc_sample_candidates.jsonl)

## Chạy lại và kiểm thử

```powershell
$private = Join-Path $env:TEMP 'vnab-v1-reservation-proposal.json'
python -B research/scripts/import_legacy.py
python -B research/scripts/group_relations.py --private-output $private
python -B research/scripts/audit_legacy_signals.py
python -B research/scripts/build_pilot.py --reservation $private
python -B research/scripts/validate_pilot.py --reservation $private
python -B research/scripts/import_pilot_review.py --review-csv research/data/pilot/pilot_review.csv --reviewer vi --reviewed-at 2026-11-26T00:00:00+07:00 --output research/data/pilot/qa_sample_reviewed.jsonl --check-only
```

Lệnh cuối đã chạy ở chế độ kiểm tra với CSV trống quyết định và mốc thử, giữ 18 mẫu pending. Khi áp dụng quyết định thật, dùng CSV đã điền, tên người duyệt và thời điểm thực tế, chọn output mới và bỏ `--check-only`.

- PASS cho kiểm schema, Unicode span, chiếu QA→MRC, truy vết TXT/mapping và đối chiếu với proposal hiện tại.
- PASS cho fixture tách namespace, nhóm lớn, 1:N/N:1, đa nhóm, phân biệt một phần/toàn bộ và import review có kiểm hash. Lần đầu fixture qua PowerShell dùng encoding mặc định và FAIL ở phép thử tiếng Việt; đã chạy lại qua UTF-8, PASS.
- PASS cho chạy lại import, group và pilot với SHA-256 không đổi. PASS cho `git diff --check`.
- NOT RUN cho duyệt nội dung thực tế, kiểm tokenizer/batch, xác nhận độc lập trên test mới và xuất train/dev.

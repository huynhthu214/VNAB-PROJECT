# Kế hoạch Vi — bàn giao trước thứ Sáu

Mốc điều chỉnh: 26–27/11/2026, bàn giao trước 22:00 ngày 27/11 (UTC+7); 28/11 OFF hoàn toàn. Không cần hoàn tất báo cáo trước OFF. Giờ dưới đây là đề xuất, bắt đầu ngay khi có thể. Đồng bộ với Thư ngay đầu và cuối buổi.

| Mốc | Task | Đầu ra / điều kiện |
|---|---|---|
| 26/11 18:00–18:30 | 01 khảo sát, chốt schema với Thư | đường dẫn thật, blocker, schema v1 |
| 18:30–20:00 | 02–03 kiểm kê/export | inventory, raw snapshot |
| 20:00–21:00 | 04 legacy | 588 câu đối chiếu, nhóm và nguồn |
| 21:00–22:30 | 05 pilot | 20 mẫu kiểm tay, MRC sample gửi Thư |
| 27/11 08:00–10:30 | 06 group và giữ test trước sinh biến thể | private reservation, candidate generator |
| 10:30–15:00 | 07 sinh/kiểm chứng | reviewed QA; pending riêng |
| 15:00–17:00 | 08 split và test mới | train/dev ổn định; test giữ riêng |
| 17:00–19:00 | 09 MRC và validation | span hợp lệ, log kiểm tra |
| 19:00–20:30 | 10 đóng gói | handoff v1 + README, data card |
| 20:30–22:00 | Thư smoke test | xác nhận load/tokenize/batch hoặc blocker |
| 28/11 | Vi OFF | Thư E1, E2 dev/train nếu khả thi |
| 29/11 | 11 hoàn thiện test và thống kê | hai người kiểm độc lập sau khóa cấu hình; chương 4 nháp |
| 30/11 | 11 đánh giá | E2/E3 test khóa, dự đoán, lỗi |
| 01/12 | 12 báo cáo/demo | phương pháp đã chọn trên dev |
| 02/12 | 12 tái lập/bảo vệ | báo cáo, slide, code/config, dữ liệu, log |

## 01–04: khảo sát và dữ liệu nguồn
- Tìm Excel 8 tỉnh, nghị quyết, test_matrix, generateTestMatrix.js, script import, config và DB thật. Ghi đường dẫn và hash. Không sửa raw.
- Introspection information_schema.columns; xác nhận bảng/cột/FK trước truy vấn. Kiểm kê theo tỉnh: distinct đơn vị cũ (tất cả và có mapping riêng), distinct đơn vị mới, mapping, toàn bộ/một phần, nghị quyết, QA theo loại; null FK, nguồn thiếu, trùng tên, nhiều đích. Snapshot thời gian và SQL. Không nhân số dòng qua join. Đối chiếu TP.HCM 493, 395/98 và 854 đơn vị mới; báo chênh lệch. Đếm chunks riêng, không dùng suy ra mapping.
- Export UTF-8 raw/unit_mapping.csv với mapping_id, old_unit_id/name/type, old_district, old_province, new_unit_id/name/type, new_province_id/name, merge_type, source_doc/url, article_no/clause_no/point_no nếu có; province_mapping.csv; legal_documents.csv (id, doc_code, title, source_url, full_text nếu tồn tại). Phân loại nghị quyết thật và tài liệu tổng hợp theo metadata, không chỉ dựa ID. Ghi missing columns; không sửa DB. Nếu DB unavailable, dùng Excel/nguồn thật với provenance và ghi rõ không xác nhận DB.
- Legacy: tìm 8 matrix, đọc header thật, giữ ID, question, type, province, required/forbidden entities, gold nếu có; đối chiếu 161+7×61=588. Không dùng 4704 output làm gold. Gắn mapping IDs nếu xác minh được; giữ benchmark lịch sử riêng; chỉ tái sử dụng mẫu đã kiểm và không trùng nhóm test.

## 05: schema và pilot
JSONL UTF-8, mỗi dòng một object. Chốt với Thư trước sinh hàng loạt:

| Field | Quy tắc |
|---|---|
| id, province, group_id, type | string ổn định, nhóm quan hệ, mã T1–T8 |
| question, context | string; context bằng chứng, không nhét câu hỏi vào context |
| context_origin | legal_original / mapping (đề xuất enum) |
| answer_text | string đáp án chuẩn; với clarify/abstain có thể là thông điệp chuẩn theo thỏa thuận |
| answer_start | int >=0 hoặc null; Python Unicode offset, context[start:start+len(answer)] == answer |
| answerable | bool; true nếu trả lời được, kể cả non-span |
| gold_entities | array tên chuẩn; thêm ID để phân biệt trùng tên |
| merge_type | toan_bo/mot_phan/null; nhiều loại dùng gold_relations |
| action | answer/clarify/abstain |
| source_doc, article_clause | string/null; nhiều nguồn dùng evidence array nếu cần |
| review_status | pending/verified/rejected (đề xuất); verified chỉ theo quy trình đã duyệt |
| mapping_ids, old_unit_ids, new_unit_ids, gold_relations, evidence | trường mở rộng đề xuất; chốt Thư; lưu nguồn từng quan hệ |
| reviewer, review_method, reviewed_at | audit, không bịa người kiểm |

Ví dụ kỹ thuật giả, KHÔNG dùng làm dữ liệu thật: context='Xã A thuộc Xã B.', answer_text='Xã B', answer_start=11 (tính bằng Python find, không hardcode). Câu tổng hợp/đếm không có span: true/null/answer. Mơ hồ false/null/clarify; ngoài phạm vi false/null/abstain. MRC subset chỉ true + span hợp lệ. Pilot 20 mẫu: T1 4, T2 3, T3 3, T4 2, T5 2, T6 2, T7 2, hai T8 mỗi nhóm 1; linh hoạt theo nguồn. Vi kiểm tay trước gửi; pilot không vào test. Gửi qa_sample.jsonl và mrc_sample.jsonl ngay khi sẵn sàng.

## 06–08: sinh, kiểm và chia tập
1. Tạo đồ thị bipartite old/new với namespace ID; gom connected components ổn định bằng hash danh sách node. Kiểm cả bằng chứng/đoạn nguồn trùng, biến thể và tên mơ hồ; nếu nhóm quá lớn hoặc câu đa nhóm, báo Vi chọn giữ chung/loại hoặc ghi rõ hạn chế. Tách nhóm test trước sinh biến thể. Giữ reservation ngoài repo chia sẻ, không commit.
2. Sinh theo nhóm: T1 một đích toàn bộ; T2 tất cả đích distinct; T3 tất cả nguồn của một đích; T4 bảo toàn từng quan hệ một phần, không suy địa chỉ; T5 tra ngược; T6 đếm distinct ID theo đúng ý định; T7 biến thể kế thừa group; T8 mơ hồ khi thực sự có nhiều ứng viên và thiếu định danh, ngoài phạm vi theo phạm vi hệ thống. Không giả định thiếu mapping là không tồn tại ngoài đời. Context legal_original phải trích đúng nguồn; mapping phải ghi là tổng hợp. Ưu tiên nguồn nguyên văn cho subset MRC nếu khả thi, thống kê theo origin.
3. Dedup câu chuẩn hóa, quan hệ, context; không xóa dấu trong bản gốc. Mỗi ứng viên pending. Đối chiếu mapping đầy đủ và nghị quyết, ghi audit. Tách pending/rejected. Vi duyệt mẫu chính thức; kiểm tự động không thay kiểm pháp lý. Không tạo hàng nghìn mẫu chưa kiểm chỉ để đạt số lượng.
4. Mục tiêu bàn giao 150–300 train+dev đã kiểm là đề xuất, ưu tiên số span đủ dùng; nếu không kịp, pilot nhỏ ổn định. Test mới 60–100, mục tiêu 80 (10/10/10/8/8/8/12/8/6 theo thứ tự 9 nhóm), ưu tiên diễn đạt tự nhiên, quan hệ chưa gặp legacy. Không ép số lượng hoặc tỷ lệ 80/10/10 nếu không đủ. Train/dev chia theo group, seed cố định, cân bằng tỉnh/loại nếu khả thi. Test do Vi giữ, có thể hoàn tất nhãn Chủ nhật nếu reservation đã khóa thứ Sáu. Hai người chấm độc lập sau khóa config, ghi bất đồng và thống nhất trước chạy test.

## 09–10: nghiệm thu và bàn giao
- Validate JSON, unique ID, field/type, action/answerable, enum, span, source, review status, quan hệ đầy đủ, dedup, overlap group/entity/evidence; chạy riêng kiểm cả test ở nơi Vi giữ. Lỗi nghiêm trọng exit nonzero. Báo cả số non-span và pending; không chỉ báo PASS chung.
- MRC export train/dev dạng {id, context, question, answers:{text:[answer_text],answer_start:[offset]}}; không đưa non-span vào MRC; báo số loại bỏ theo lý do. Kiểm tokenizer truncation và offset với Thư.
- Thư nhận qa_train.jsonl, qa_dev.jsonl, mrc_train.jsonl, mrc_dev.jsonl, qa_sample.jsonl, mrc_sample.jsonl, split_manifest.csv (train/dev ONLY), inventory.xlsx, data_card.md, README.md, validation.log, checksums/version, schema và lệnh tái lập. Legacy giữ riêng, chỉ chia sẻ nếu không lộ nhóm test và có mục đích rõ. Không gửi qa_test/mrc_test hay private manifest. Nếu chưa tạo xlsx được, CSV tạm + ghi blocker.
- README: cách load, trường, filter, seed, nguồn, lệnh, số thực, hạn chế, phiên bản. Data card: phạm vi, provenance, quy trình, phân bố, license chưa xác nhận, audit, leakage, context origin, hạn chế và changelog. Thư thử load_dataset('json', data_files={'train':..., 'validation':...}), tokenize và một batch nếu có môi trường. Ghi xác nhận thật, không tự nhận đã nhận file.
- Nếu thiếu thời gian: ưu tiên schema/pilot, train/dev MRC đã kiểm, reservation test, README/validation; hoãn demo, báo cáo, nhóm khó. Nếu GPU không chạy, Thư dùng inference theo kế hoạch và báo GVHD. Không yêu cầu Vi online thứ Bảy.

## 11–12: sau OFF
29/11: hoàn thiện test, hai người kiểm độc lập sau khi khóa cấu hình; thống kê số mẫu, tỉnh, type, span, origin, độ dài, nhóm; viết chương 4. 30/11: E2/E3 trên test đã khóa; chấm thực thể, quan hệ, hành động, nguồn, độ trễ; phân tích lỗi thiếu/sai thực thể, quan hệ, đếm, nguồn, clarify/abstain, retrieval/reader (chỉ kết luận nguyên nhân khi có log). 01/12: hoàn thiện báo cáo và demo phương pháp chọn trên dev, không ép model fine-tune. 02/12: kiểm tái lập, config/seed/hash, slide, phản biện. Không sửa test sau khi xem kết quả rồi gọi là độc lập; nếu sửa lỗi nhãn phải ghi phiên bản và báo ảnh hưởng.

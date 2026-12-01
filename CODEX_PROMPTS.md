# Prompt triển khai Codex — chạy tuần tự

Mở repo gốc trong Codex. Đặt bốn file tại root; nếu AGENTS.md đã có, hợp nhất thủ công. Đặt tài liệu nguồn trong docs/ nếu chưa có, không commit tài liệu nhạy cảm. Mỗi prompt là một nhiệm vụ độc lập: dán phần tương ứng, kiểm diff và kết quả rồi mới tiếp tục. Không giao tất cả cùng lúc. Các prompt kế thừa AGENTS.md và VI_TASKS.md. Nếu task bị chặn, báo rõ và chuyển phần độc lập; không bịa đầu ra.

## Task 01 — khảo sát (chỉ đọc)
```text
Đọc AGENTS.md, RESEARCH_CONTEXT.md, VI_TASKS.md, CODEX_PROMPTS.md và tài liệu nguồn thật. Chạy git status, khảo sát repository, tìm Excel 8 tỉnh, nghị quyết, test_matrix, generateTestMatrix.js, import scripts, schema/migrations, API và Docker. Không sửa file, không chạy DB migration, không in secrets. Trả bảng đường dẫn thật, schema dự kiến, cách truy cập DB an toàn, nguồn thiếu, blocker và kế hoạch 02–10 để bàn giao trước 22h 27/11. Phân biệt báo cáo lịch sử với trạng thái hiện tại. Dừng để tôi duyệt.
```

## Task 02 — kiểm kê DB
```text
Dựa kết quả Task 01, tạo research/scripts/inventory.sql và hướng dẫn chạy read-only. Introspect schema thật trước khi viết query. Nếu được phép kết nối, chỉ SELECT trong transaction READ ONLY; không chạy schema.sql/migration. Thống kê từng tỉnh theo VI_TASKS, distinct ID, mapping toàn bộ/một phần, nguồn thiếu, trùng tên, nhiều đích, chunks riêng. Kiểm tra join không nhân dòng, so với báo cáo 493/395/98 TP.HCM và 854 đơn vị mới. Xuất inventory.xlsx nếu có thư viện được phép, nếu không CSV tạm. Ghi snapshot, SQL, số thực, chênh lệch và blocker. Nếu DB không truy cập được, không bịa số; chuẩn bị query và kiểm kê Excel nếu có.
```

## Task 03 — export nguồn
```text
Tạo script export read-only hoặc hướng dẫn export từ DB/Excel đã xác nhận. Xuất research/data/raw/<snapshot>/unit_mapping.csv, province_mapping.csv, legal_documents.csv theo VI_TASKS; UTF-8, nguồn và ID đầy đủ, checksum, metadata. Kiểm tra header thật, null, encoding, số dòng, FK; không xuất embedding, qa_logs hay bí mật. Phân biệt văn bản gốc và tổng hợp. Không sửa raw hoặc DB. Viết manifest snapshot và báo lỗi. Chạy trên nguồn thật nếu có quyền; nếu không, fixture riêng và ghi NOT RUN đối với nguồn thật.
```

## Task 04 — legacy 588
```text
Tìm và đọc tám test_matrix và generateTestMatrix.js. Tạo script import_legacy.py dựa header thật; bảo toàn question, ID, type, province, required/forbidden entities, provenance. Đối chiếu 161+7×61=588; không lấy 4704 kết quả làm QA. Map về ID/quan hệ khi xác minh được, gắn pending nếu chưa đủ bằng chứng. Lưu legacy riêng và thống kê theo tỉnh/nhóm. Không đưa legacy vào test mới. Báo mẫu không map được và các biến thể gần trùng. Không chạy lại batch LLM.
```

## Task 05 — schema và pilot ngay tối 26/11
```text
Tạo research/schema/qa.schema.json, README schema và công cụ validate span. Dùng field trong VI_TASKS, đề xuất rõ enum/trường mở rộng để tôi và Thư duyệt. Tạo 20 mẫu đại diện từ nguồn thật, pending cho đến khi tôi kiểm; không tự đánh dấu verified. Tính offset Python, không hardcode. Xuất qa_sample.jsonl và mrc_sample.jsonl theo format Hugging Face sau duyệt; ghi số mẫu span/non-span và cách load. Ưu tiên gửi pilot cho Thư ngay, không đợi dataset lớn. Nếu thiếu nguồn, báo số thực có thể tạo, không dùng fixture làm mẫu thật.
```

## Task 06 — group và reservation trước sinh
```text
Tạo script group_relations.py: đồ thị old/new namespace, connected components, ID ổn định, mapping quan hệ, kiểm trùng evidence/legacy/biến thể. Thống kê kích thước nhóm và đề xuất cách cân bằng tỉnh/type. Tạo cơ chế nhận private reservation từ Vi (đường dẫn ngoài repo, không log ID test). Không tự quyết định nhóm test nếu chưa được Vi duyệt. Tạo train/dev candidate pool loại nhóm test trước sinh biến thể. Kiểm thử đồ thị nhỏ, quan hệ 1:N/N:1, ID trùng namespace, nhóm lớn và câu đa nhóm. Báo leakage còn lại và dừng để duyệt reservation.
```

## Task 07 — sinh và kiểm chứng QA
```text
Tạo generate_qa.py cho T1–T8 theo VI_TASKS và schema đã duyệt. Gom đầy đủ mapping theo ID, không trả thiếu đích/nguồn, giữ từng merge_type; không suy địa chỉ từ một phần. Context ghi origin đúng; source/điều khoản chỉ lấy từ dữ liệu thật. T7 kế thừa group; T8 mơ hồ có ứng viên thật, ngoài phạm vi theo scope. Chỉ sinh từ pool đã loại test. Dedup, audit và xuất candidates pending; tạo review queue dễ kiểm (CSV/JSONL), script áp dụng quyết định review của Vi, không tự verified. Test fixture riêng cho từng nhóm, offset Unicode, thiếu nguồn và trùng tên. Báo số ứng viên/verified/pending thực tế; ưu tiên 150–300 train/dev nếu kiểm được, không ép số.
```

## Task 08 — split và kiểm leakage
```text
Tạo split_dataset.py nhận reviewed QA và private reservation, seed cố định. Chỉ verified vào train/dev; chia theo group, cân bằng tỉnh/type khi khả thi. Kiểm overlap ID, group, quan hệ, thực thể, câu chuẩn hóa, context/evidence; báo rõ hạn chế và không tự chia nhóm lớn. Xuất qa_train/dev và manifest chỉ train/dev. Test mới Vi giữ riêng, 60–100 mục tiêu, không đưa test vào repo/log/handoff. Cung cấp lệnh kiểm riêng cả ba tập trên máy Vi mà không in nội dung test. Không thay đổi reservation đã khóa. Báo số thực và tỷ lệ; không ép 80/10/10.
```

## Task 09 — MRC + validation
```text
Tạo export_mrc.py và validate_dataset.py. Chỉ xuất answerable true, action answer, span int hợp lệ, context slice đúng; answers.text và answers.answer_start là array. Không ép non-span. Validate ID, schema, enum, nguồn, review, quan hệ, duplicate, group overlap và reservation; exit nonzero nếu lỗi nghiêm trọng. Test fixture cho offset sai, thiếu nguồn, pending, group overlap, câu clarify, nhiều quan hệ. Chạy trên train/dev thật nếu có; ghi validation.log đã loại bí mật, số mẫu/loại bỏ, PASS/FAIL/NOT RUN. Cung cấp snippet Hugging Face load_dataset và kiểm tokenizer/batch cho Thư; không tự train.
```

## Task 10 — đóng gói bàn giao trước 22h 27/11
```text
Tạo research/handoff/v1.0 hoặc phiên bản pilot có tên rõ. Đóng gói qa_train/dev, mrc_train/dev, qa_sample, mrc_sample, manifest train/dev, inventory, schema, README, data_card, validation.log, checksums và lệnh tái lập. Không đưa test, private reservation, raw không cần thiết, secrets hoặc output LLM vào gói. Kiểm danh sách ZIP, hash và load JSONL. Ghi số thật, phiên bản, hạn chế, phần chưa xong và hướng dẫn Thư chạy độc lập thứ Bảy. Nếu validation fail, không gọi release chính thức; tạo pilot đã kiểm hoặc báo blocker. Không tự gửi/push; tôi sẽ bàn giao và yêu cầu Thư xác nhận load/tokenize/batch. Cập nhật STATUS.md.
```

## Task 11 — Chủ nhật trở đi: thống kê, test, chấm
```text
Chỉ thực hiện sau OFF. Tạo script thống kê dataset và chấm QA end-to-end theo thực thể/quan hệ/action/source, latency; EM/F1 MRC riêng. Vi giữ test ngoài repo; chỉ chạy test khi hai người đã khóa config/checkpoint/prompt/ngưỡng và hoàn tất kiểm nhãn độc lập. Lưu dự đoán gốc, config/seed/hash, lỗi và bất đồng chấm; không sửa test hoặc model theo kết quả rồi gọi là độc lập. Tạo bảng thống kê tỉnh/type/span/origin/độ dài và bảng lỗi; không bịa metric, không gộp kết quả lịch sử với mới. Nếu chưa có dự đoán, tạo script/template và ghi NOT RUN.
```

## Task 12 — báo cáo và demo
```text
Từ kết quả thật đã khóa, hỗ trợ Vi viết nội dung chương dữ liệu, lưu đồ, bảng thống kê, hạn chế và hướng dẫn tái lập. Chỉ đề xuất tích hợp demo phương pháp chọn trên dev; không sửa backend/frontend nếu chưa được duyệt. Không thêm tính năng ngoài phạm vi. Kiểm tra đường dẫn, config, version, nguồn, giấy phép và số liệu. Chuẩn bị checklist bảo vệ và báo rõ phần chưa hoàn thành. Không tuyên bố thuật toán mới hoặc đã fine-tune nếu không có log.
```

## Prompt tiếp tục khi đổi phiên
```text
Đọc AGENTS.md, VI_TASKS.md, research/STATUS.md và git diff. Xác nhận task gần nhất, đầu ra thật, blocker và version/hash. Không chạy lại bước có nguy cơ ghi đè. Tiếp tục đúng task tiếp theo được tôi chỉ định, ưu tiên bàn giao train/dev trước 22h 27/11. Báo nếu thiếu ngữ cảnh hoặc quyền.
```

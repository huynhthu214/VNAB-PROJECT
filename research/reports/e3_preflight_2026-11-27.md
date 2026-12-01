# E3 — chuẩn bị ngày 27/11/2026

## Trạng thái kiểm tra chỉ đọc

| Thành phần | Kết quả |
|---|---|
| Docker | Engine và CLI 29.7.2. PostgreSQL container đang chạy và healthy, Adminer đang chạy. Không thấy container VNAB backend hoặc embedding/reranker đang chạy. Sandbox từ chối lần đọc Docker đầu, kiểm tra có quyền chỉ đọc sau đó đạt. |
| PostgreSQL | 16.14, pgvector 0.8.6, pg_trgm 1.6. Đã truy vấn trong transaction repeatable read, READ ONLY, statement timeout và rollback. |
| Kho truy hồi | 3.263/3.263 chunk có embedding bge-m3 1.024 chiều và content_tsv. 3.254 chunk có tỉnh, 9 chunk không gắn tỉnh. Có 2.487 mapping, 0 mapping có article_no. Không thiếu name_norm trên bảng đơn vị đã kiểm. |
| Node/API | Node 24.13.0 có sẵn. GET localhost 3000 /api/v1/health không kết nối được; không thấy listener cổng 3000. Route POST đọc code, chưa gọi. |
| Embedding/reranker | Code khai báo BAAI/bge-m3 và BAAI/bge-reranker-v2-m3, POST /embed và /rerank. Cổng localhost 8001 không có phản hồi OpenAPI. Chưa xác nhận revision model đã tải hoặc một lượt inference thật. |
| LLM | Code đăng ký Gemini gemini-3.5-flash-lite và Cohere command-a-plus-05-2026. Đây là model ID từ code, xác thực, quota, chi phí và khả dụng runtime chưa đo. |

[SQL chỉ đọc để xác nhận lại snapshot](../scripts/e3_snapshot_readonly.sql) · [Cấu hình nháp và ba fingerprint](e3_run_config_draft.json). Fingerprint băm trong PostgreSQL, không xuất vector hoặc chunk. Ghi snapshot lại nếu chọn DB clone và so cả ba hash. Việc tồn tại số điều khoản trên chunk khác với số article_no trong bảng mapping, nên phải báo mức hỗ trợ căn cứ thực tế của từng phương pháp.

## Các đường thực thi

Các phương pháp đều dùng POST /api/v1/qa/ask với question và model; truyền cùng provider cho các phương pháp có LLM. Condition đề xuất để giống bản input-only test là **question-only, không cấp tỉnh oracle**, áp dụng giống nhau cho dev, chính và challenge.

| Phương pháp | Giá trị model | Cấu hình đề xuất |
|---|---|---|
| M1 | rule_based | NORMALIZE_VN=true và LOOKUP_NORMALIZE gồm rule_based. Tra cứu cấu trúc. |
| M2 | naive_rag | Vector top 5, cosine similarity > 0,4, prompt trả lời chung. |
| M4 | modular_rag | Cùng chuẩn hóa với M1. Router tra cấu trúc trước, fallback hybrid vector 5 + keyword 5, RRF k=60, giữ 5 context. |
| M3 tùy chọn | advanced_rag | Rewrite và rerank bật, vector top 20, giữ 12. Ngưỡng 0,90 thường và 0,45 cho synthetic theo code. Chỉ thêm sau dev nếu service và quota ổn. |

Hash Git commit và source file, hai prompt template từ code và dataset SHA-256 nằm trong config nháp. Thiết lập hiện vẫn là đề xuất, chưa xác nhận env của process chạy thực tế. Khi chuẩn bị dịch vụ, ghi revision/checksum local của embedding và reranker, provider dùng chung, giá trị cờ không bí mật, phiên bản runtime và chính sách log. Seed của run dùng cho công cụ nghiên cứu; route backend không cung cấp seed cho model LLM.

## Điều kiện trước khi gửi POST

Controller gọi INSERT INTO qa_logs khi có trả lời, no_answer hoặc không có kết quả, kể cả M1 và khi session_id vắng. Log có thể lưu câu hỏi, đáp án, câu rewrite, routing, confidence, điểm rerank, token và thời gian. INSERT lỗi được bắt và có thể trả qa_log_id=null trong response thành công. Nếu DEBUG_PROMPT_LOG=1, M3 còn append sang prompt_debug.jsonl; đặt cờ này bằng 0. Batch không gọi route feedback. Các phương pháp RAG có thể gửi câu hỏi và đoạn truy hồi tới provider đã chọn. Backend có retry provider riêng; batch client không retry POST.

Vi cần xác nhận **endpoint loopback của backend thí nghiệm cách ly**, DB clone được phép ghi qa_logs và chính sách lưu/thu hồi log, provider được phép nhận dev và mức quota/chi phí. Nếu DB có dữ liệu dùng chung, cần môi trường khác hoặc adapter đọc-only được duyệt. Chỉ sử dụng input-only test sau khi khóa cấu hình và xác nhận quyền gửi test tới provider. Phiên chuẩn bị này chưa gọi POST, khởi động hoặc thay đổi dịch vụ.

## Chạy dev và phân tích 9 dòng

Đã chạy lại smoke offline trên 50 Full QA dev. 41 dòng có dữ liệu cấu trúc và 9 dòng chưa hỗ trợ hoặc chưa phân giải. Toàn bộ câu có latency. Coverage 41/50 là mức hỗ trợ của lookup offline, **không phải accuracy của M1 backend**.

| Nguyên nhân | Số dòng | Phân loại |
|---|---:|---|
| T5 tra ngược | 2 | Bộ dò offline một chiều, chưa xây quan hệ mới → cũ. |
| T6 đếm | 2 | Bộ dò offline tránh intent đếm. |
| T3 nhiều nguồn | 1 | Câu nêu nhiều nguồn, bộ dò offline cần chọn được đúng một đơn vị cũ. |
| T1 cạnh tranh tên | 2 | Một dòng có tên khác khớp chuỗi con cùng huyện. Một dòng có ứng viên cùng tên ở tỉnh/huyện khác mà chuỗi huyện vẫn khớp một phần. |
| T8 mơ hồ và ngoài phạm vi | 2 | Bộ dò offline không có chính sách clarify/abstain đáng tin cho các intent này. |

Đây là giới hạn offline, không thấy lỗi API vì chưa gọi API. Output smoke nằm trong research/data/e3_preflight_2026-11-27/. Fixture HTTP phân biệt answer, no_answer, HTTP 429/5xx, malformed và transport failure. Bộ runner giữ raw, HTTP status/error_code, latency p95, qa_log_id và coverage. Entity IDs, relations, count, action và căn cứ được chấm từ bản annotation chuẩn hóa, không tự suy từ danh sách nguồn mà API trả về. Thiếu trường đánh dấu null và báo mẫu số; HTTP lỗi không biến thành câu trả lời sai ngữ nghĩa hoặc no_answer.

Sau khi được duyệt môi trường, sao chép config nháp vào thư mục nghiên cứu bị ignore, điền api_base, runtime_confirmation, write_approval_reference và provider_approval_reference. Chạy 50 dev, từng phương pháp, sau khi GET health và kiểm lại snapshot. Không chỉnh cấu hình theo test.

~~~powershell
$cfg='research/data/e3_dev_config.json'
foreach($model in 'rule_based','naive_rag','modular_rag') {
    python -B research/scripts/e3_http_batch.py run --config $cfg --split dev --model $model --output-dir "research/data/e3_dev_run_v1/$model" --authorize-qa-logs
    if ($LASTEXITCODE -ne 0) { throw "E3 dev stopped: $model" }
}
~~~

Annotation JSONL có id, action, entity_ids, relations, citations và count nếu áp dụng. Giữ các trường không xác định là null. Relation gồm old_unit_id, new_unit_id, merge_type. Căn cứ gồm source_doc, article, clause. Dùng lệnh grade bên dưới với split dev, output trong research/data và không truyền private-test-dir.

## Khóa và chạy Chủ nhật 29/11

Sau dev, lưu config cuối ngoài repo. Đặt status=locked, dev_decision_reference, danh sách models thực sự chọn và SHA-256 hai file input-only vào test_input_sha256.main/challenge. Tính hash bằng Get-FileHash mà không đọc nội dung ra màn hình. Ghi xác nhận riêng cho test vào test_write_approval_reference và test_provider_approval_reference. Chạy lại SQL chỉ đọc, so snapshot, xác nhận Git và hash prompt/model trước khi gửi.

~~~powershell
$cfg = '<config đã khóa ngoài repo>'
$privateTest = '<thư mục test khóa ngoài repo>'
$privateRuns = '<thư mục run riêng ngoài repo>'
foreach($split in 'main','challenge') {
    foreach($model in ((Get-Content -Raw $cfg | ConvertFrom-Json).models)) {
        python -B research/scripts/e3_http_batch.py run --config $cfg --split $split --model $model --private-test-dir $privateTest --output-dir "$privateRuns/$split/$model" --authorize-qa-logs
        if ($LASTEXITCODE -ne 0) { throw "E3 stopped: $split/$model" }
    }
}

# Sau khi annotation được duyệt, chạy riêng cho mỗi split và model.
python -B research/scripts/e3_http_batch.py grade --split main --private-test-dir $privateTest --run-dir "$privateRuns/main/rule_based" --annotations '<annotations main riêng>' --output-dir "$privateRuns/main/rule_based_score"
python -B research/scripts/e3_http_batch.py grade --split challenge --private-test-dir $privateTest --run-dir "$privateRuns/challenge/rule_based" --annotations '<annotations challenge riêng>' --output-dir "$privateRuns/challenge/rule_based_score"
~~~

Chỉ người chấm truy cập gold. Giữ raw, annotation và kết quả test ở vùng riêng. Dùng summarize_evaluations.py trên evaluation.json cùng split, checksum, seed và config; giữ hai bảng chính/challenge riêng.

## Retriever–reader và thời gian

Adapter nghiên cứu nhận id/question, truy xuất top-k trên snapshot đã khóa, đưa đoạn truy xuất thật vào tokenizer fast của checkpoint Thư, giữ offset context và chọn span. Ghi checkpoint/hash, tokenizer/revision, chunk IDs, score, raw answer và latency. Hiệu chỉnh top-k và ngưỡng từ chối trên dev. Với câu nhiều đích, đếm hoặc làm rõ, báo giới hạn của extractive reader. Chưa có checkpoint xác nhận và service đang nghỉ, nên đây là nhánh mở rộng NOT RUN.

Smoke offline mới đo trung bình khoảng 41 ms/câu, p95 khoảng 65 ms trên 50 câu, chỉ tương đương khoảng 2 giây phần lookup offline. Backend, embedding và provider chưa có mẫu đo thật. Ước tính tuần tự khi có dịch vụ là 50 × tổng mean latency từng phương pháp cho dev, 100 × tổng mean cho test chính cộng challenge. Ba phương pháp có 150 POST dev và 300 POST test; thêm M3 thành 200 và 400. M3 rewrite có thể gọi thêm LLM. Dùng 5–10 câu dev đầu được phép chạy để cập nhật dự trù warm-up, p95, retry và quota; không dùng thời gian từ benchmark lịch sử.

# E3 dev — lần chạy 27/11/2026

## Clone và runtime

Tạo clone PostgreSQL độc lập dùng cùng image với nguồn. Dump custom từ kết nối gốc có default_transaction_read_only, bỏ dữ liệu qa_logs. Restore vào clone, kiểm ba fingerprint chunks, legal_documents và structured_lookup trước khi mở API. Clone lắng nghe 127.0.0.1:55432. Role Node chỉ đọc dữ liệu và được insert qa_logs, không có quyền sửa mapping. Backend chạy code hiện tại trên 127.0.0.1:3101. Bootstrap E3 dùng thư mục riêng, tắt DEBUG_PROMPT_LOG và chặn outbound HTTP ở M1. GET health PASS. Không chỉnh mã production.

| Chỉ số | Quan sát |
|---|---:|
| Dump | 16.524.656 byte |
| Chuẩn bị clone, kiểm fingerprint và health Node | 29,43 s |
| Memory clone lúc kiểm sau batch | 87,57 MiB |
| Working set Node lúc kiểm | 68,1 MiB |
| Peak working set Node lúc kiểm | 74,9 MiB |
| qa_logs gốc trước/sau full M1 | 18.396 / 18.396 |
| qa_logs clone khi mới tạo / sau smoke / sau batch | 0 / 9 / 59 |

Sau lượt M1, ba fingerprint clone vẫn khớp. Không phát hiện prompt_debug.jsonl. Python đã có dependencies FastAPI, Torch và Sentence Transformers. Node resolve được express, pg, dotenv, axios, Google SDK và Cohere SDK. Máy có 15,6 GiB RAM, 2,2 GiB RAM khả dụng lúc preflight, khoảng 102 GiB đĩa trống và Torch không thấy CUDA. Cache chuẩn chưa có hai model. Service gốc nạp cả embedding lẫn reranker lúc import nên hiện chưa bật. Trọng số chính khoảng 4,54 GB cộng tokenizer/cache. Với 50–100 Mbps, riêng tải khoảng 6–13 phút nếu duy trì được tốc độ, chưa tính thời gian nạp. [Kho BGE-M3](https://huggingface.co/BAAI/bge-m3/tree/main) · [Kho BGE reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3/tree/main)

## Kết quả đo M1 thật trên dev

Cùng 50 Full QA đã phát hành, gửi question-only, không cấp tỉnh, context hay gold. Smoke 9 câu đại diện trước batch đầy đủ. Client không retry. Không có provider inference hoặc token usage M1.

| Pha | POST | Có trả lời hoặc yêu cầu làm rõ | no_answer | HTTP/transport lỗi | Mean | p50 | p95 | Lượt đầu |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Smoke | 9 | 8 | 1 | 0 | 71,1 ms | 43,9 ms | 220,6 ms | 220,6 ms |
| Full dev | 50 | 49 | 1 | 0 | 33,4 ms | 35,0 ms | 51,3 ms | 26,6 ms |

49/50 là coverage phản hồi. Trong 49 có dạng yêu cầu làm rõ và cần đánh giá nội dung. API trả source metadata trên 47/50, section có giá trị trên 2/50. Metadata nguồn là tín hiệu để review, không phải điểm đúng căn cứ. Trả lời ngoài phạm vi có no_answer phù hợp đáp án abstain. 49 hàng còn lại cần chấm nội dung, trong đó hàng mơ hồ có tín hiệu yêu cầu bổ sung địa phương. Accuracy hiện để null với mẫu số 50.

Raw và CSV review giữ tại research/data/e3_isolated_2026-11-27/, đã ignore. Cột answer_grade chấp nhận correct, partially_correct, incorrect, no_answer, system_error. Cột citation_review chấp nhận correct, partial, missing, wrong, not_applicable. Dùng reviewed_action và ghi chú thực thể/quan hệ để rà. Sai khác hệ thống giữ riêng; accuracy cuối dùng đúng 50 mẫu làm mẫu số. Entity/relation/citation score cần nhãn chuẩn hóa đã xác nhận.

~~~powershell
$run='research/data/e3_isolated_2026-11-27'
$filled = Read-Host 'Duong dan CSV review M1 da dien'
python -B research/scripts/review_e3_m1_dev.py --run-dir "$run/m1_dev" --reviewed-csv $filled --output-dir "$run/m1_review_confirmed"
~~~

## Provider đã duyệt có điều kiện

Vi đã duyệt Cohere Command A+ cho dev nếu key còn quota miễn phí, ngân sách 0 USD. Chỉ xác nhận biến môi trường Gemini và Cohere đã được cấu hình, chưa xác minh key thuộc tier nào, số quota còn lại hoặc quyền model của tài khoản. Kiểu trả về của checkApiKey trong SDK hiện chỉ có valid, organizationId và ownerId. Cần thông tin quota/tier từ Dashboard. Chưa gửi câu hỏi lên provider.

M2/M4 cùng Cohere command-a-plus-05-2026. Tài liệu Cohere nêu Command A+ miễn phí tới giới hạn áp dụng, trial 20 request/phút và hạn mức tới 1.000 lượt/tháng theo loại key. Dự trù hai phương pháp tối đa 18 lượt smoke và 100 lượt batch ban đầu. Trong tình huống tất cả truy vấn đi qua LLM và retry đủ hai lần theo backend, trần tính toán là 354 attempts; quota cần được tính cả retry và lượt đã dùng. Chạy tuần tự, dự kiến pace khoảng 18 request/phút, client retry bằng 0, dừng lỗi hệ thống hoặc hết quota thay vì bật billing. Nếu chỉ có lượt ban đầu, 118 request ở pace này cần tối thiểu gần 7 phút; cộng retry hoặc latency bình quân cao sẽ dài hơn. M4 đi nhánh SQL có thể giảm số lần gọi.

Envelope dự trù 4.000 input + 800 output token mỗi lượt là giả định để tính, tương đương tối đa khoảng 472.000 input và 94.400 output cho 118 lượt ban đầu. Chưa đo token thực tế. Nếu key được xác minh thuộc quota miễn phí thì dự trù là 0 USD theo điều kiện đã duyệt. Khi có runtime provider, đo từng lượt attempt, token, retry ở điều kiện dev; qa_logs hoặc token usage của lần cuối không đủ để suy ngược mọi attempt. [Command A+](https://docs.cohere.com/docs/command-a-plus) · [Rate limits](https://docs.cohere.com/docs/rate-limits)

## Trạng thái khóa và Chủ nhật

M1 đã có config và fingerprint riêng cho lần chạy thực tế. Khóa chung E3 vẫn chờ M2/M4 được smoke, chạy đủ dev và xác nhận quy tắc chấm. Điều kiện đề xuất giữ question-only và seed nghiên cứu, provider Cohere cho M2/M4, DEBUG_PROMPT_LOG=0, timeout 90 s, không retry từ batch client. M3 và reranker giữ tùy chọn, chưa quyết định dựa trên dữ liệu test. Dùng các lệnh chạy/chấm chính và challenge riêng trong [hướng dẫn preflight](e3_preflight_2026-11-27.md#khóa-và-chạy-chủ-nhật-2911), chỉ sau khi full config được khóa và có quyền chạy test riêng. Quyền Cohere hiện tại chỉ áp dụng dev.

**PASS** cho clone, fingerprint, quyền ghi, Node health, M1 smoke/full và công cụ review. **BLOCKED** cho embedding/reranking do cache trống và tài nguyên lúc preflight. **NOT RUN** cho provider thật, M2/M4/M3, chấm nội dung 49 dòng và test.

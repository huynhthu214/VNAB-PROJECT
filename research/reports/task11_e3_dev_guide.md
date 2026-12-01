# Task 11 — chạy thử E3 trên dev và chuẩn bị đánh giá

## Các phương pháp hiện tại

| Phương pháp | Hiện trạng và điều kiện |
|---|---|
| Rule-based có chuẩn hóa | Backend nhận `model=rule_based`, dùng SQL tra cứu. Khi chạy baseline thực tế, ghi các cờ chuẩn hóa và commit. Bản smoke offline ở đây dùng workbook đã export và chỉ hỗ trợ tra một chiều theo tên cũ và huyện. |
| Naive RAG | Backend nhận `naive_rag`. Cần chỉ định kho chunk, model embedding, cấu hình top-k và provider trên môi trường thực nghiệm đã được duyệt. |
| Modular RAG | Backend nhận `modular_rag`. Ghi cấu hình router và hybrid/RRF, kho truy hồi, provider và version. |
| Advanced RAG | Backend nhận `advanced_rag`. Chỉ đối chiếu nếu rewriting, reranker, ngưỡng và chi phí được chốt cùng các điều kiện còn lại. |
| Retriever + Extractive Reader | Chuẩn bị contract câu hỏi phía dev. Chờ checkpoint/tokenizer tương thích từ Thư. Đánh giá end-to-end phải chạy reader trên context do retriever lấy. |

Route hiện nhận `question`, `model`, `llm_provider`, `province_code` hoặc `province_id`. Controller có thao tác ghi `qa_logs` cả khi chạy rule-based. Việc export request trong phiên này chỉ tạo JSONL. Chạy thật qua HTTP cần môi trường đã được nhóm duyệt cho log và provider, hoặc adapter đọc-only được chấp thuận. Không gọi production khi cần giữ DB chỉ đọc.

## Lệnh đã chạy trên dev

```powershell
$run = 'research/data/task11_dev_v1'
python -B research/scripts/test_task11.py -v
python -B research/scripts/run_e3_dev.py --mode smoke --output-dir "$run/offline"
python -B research/scripts/run_e3_dev.py --mode requests --provider gemini --output-dir "$run/requests"
python -B research/scripts/evaluate_dev.py --protocol e2e --predictions "$run/offline/predictions.jsonl" --config "$run/offline/run_config.json" --output-dir "$run/evaluated"
python -B research/scripts/summarize_evaluations.py --reports "$run/evaluated/evaluation.json" --output-dir "$run/summary" --chart
```

Smoke offline dùng câu hỏi của 50 dòng dev và snapshot mapping đã loại các dòng cách ly. Có 41 dòng trả được dự đoán cấu trúc, 9 dòng đánh dấu chưa hỗ trợ hoặc chưa phân giải. Đây là phép chạy kỹ thuật, không đại diện cho Rule-based backend và không phải bảng so sánh phương pháp. Các request cho bốn model backend và một adapter reader chỉ được xuất ra, chưa được gửi. Bản raw, per-sample và bảng/biểu đồ đặt ở `research/data/` đã ignore. Dùng thư mục mới nếu chạy lại đo latency.

## Contract chấm

- **MRC có gold context** đo EM và token F1 sau NFC, gấp hoa thường, tách dấu câu và giữ dấu tiếng Việt. Dự đoán JSONL có `id`, `text`, có thể có `latency_ms` và `raw`. Trường cấu hình bắt buộc gồm version dataset, SHA-256 của MRC dev, snapshot fingerprint, seed, revision Git, phương pháp, phiên bản checkpoint hoặc phương pháp và condition ID. Chỉ chạy lệnh `evaluate_dev.py --protocol mrc` khi đã có dự đoán thật. Phiên này công thức MRC đã kiểm bằng fixture.
- **QA end-to-end** đưa câu hỏi và cùng chính sách scope cho các phương pháp. Dự đoán JSONL theo `id`, kèm `entity_ids`, `relations` (cũ, mới, merge type), `action`, `citations` (mã văn bản, điều, khoản), `count` khi phù hợp, `latency_ms` và `raw`. Chuẩn hóa từ đáp án thô theo quy tắc được khóa hoặc chấm độc lập. Nếu một trường không thể suy ra đáng tin, dùng null và ghi coverage. Mảng rỗng được dùng khi phương pháp khẳng định không có thực thể, quan hệ hoặc căn cứ. Báo cả mẫu số được chấm. Nếu không thể ánh xạ loại mơ hồ từ output backend, giữ raw để kiểm thay vì quy đổi tự động. Căn cứ chỉ chấm đến cấp có trong gold metadata đã khóa.
- `evaluate_dev.py` kiểm tập ID đầy đủ, checksum dev đã phát hành, hash dự đoán, cấu hình, seed và ngữ cảnh trước khi chấm. Output có breakdown theo tỉnh, loại và origin, per-sample, raw, mean và p95 latency. `summarize_evaluations.py` chỉ gộp cùng protocol, checksum dev, split, seed và condition ID. Không so EM/F1 của MRC gold context trực tiếp với điểm E3.

## Khi nhận checkpoint từ Thư

1. Ghi tên và hash checkpoint, tokenizer, revision, chỉ số được chọn từ dev, config huấn luyện và seed.
2. Xác nhận tokenizer fast và kiểm offset Unicode. Kiểm schema output và một batch dev. Chốt cách xử lý truncation, cửa sổ và ngưỡng không trả lời.
3. Giữ kiến thức truy hồi chung cho E3. Ghi chunk snapshot, embedding, index và thông số retriever. Tách log truy hồi, raw answer, trường đã chuẩn hóa và latency. So trên cùng tập dev và cùng điều kiện phạm vi tỉnh.
4. Trước tối Chủ nhật 29/11, Vi và Thư xác nhận nhãn, khóa phiên bản test, config, prompt, provider, checkpoint và seed. Thứ Bảy chỉ chạy dev hoặc phần E1/E2 của Thư nếu phù hợp, không phụ thuộc Vi. Vi bận từ 18:00 ngày 27/11.
5. Sau khi khóa và có quyền chạy, xử lý riêng test chính và challenge, giữ raw và ghi lỗi thật. Không dùng test để chọn ngưỡng hoặc chỉnh pipeline. Nếu thiếu checkpoint, môi trường E3 hay gold đã duyệt, phần tương ứng vẫn NOT RUN.

# Gỡ phụ thuộc embedding cho M2 và M4

## Đường đi thực tế

- M2 gọi `vectorSearchTopN(question)` rồi POST chuỗi câu hỏi gốc tới `/embed`. Không dùng reranker.
- M4 thử SQL trước. Bộ chuẩn hóa sử dụng biến cục bộ của nhánh SQL. Khi SQL tìm được kết quả, nhánh này trả trực tiếp. Nếu rơi xuống truy xuất hybrid, M4 gọi embedding trên câu hỏi gốc và truy xuất từ khóa. Không dùng reranker.
- M3 viết lại câu hỏi trước truy xuất và gọi `/rerank` trên danh sách ứng viên sau truy xuất. Cấu hình mặc định lấy 20 ứng viên và giữ tối đa 12 đoạn cho bước tạo đáp án. Hoãn M3 và retriever-reader.

## Tài nguyên và nguồn gốc checkpoint

RAM khả dụng lúc đo là 3,42 GiB trên 15,64 GiB. Ổ đĩa còn 102,23 GiB. PyTorch không phát hiện CUDA trên máy local. Docker báo 12 CPU và khoảng 7,58 GiB RAM cho VM, dùng chung tài nguyên máy. Cache đầy đủ chứa weights float32 khoảng 2,12 GiB. Nên có khoảng 5–6 GiB RAM khả dụng trước khi thử chạy CPU, đây là dự trù. Local adapter chỉ nạp encoder khi nhận yêu cầu dev đầu tiên. Phương án ưu tiên hiện tại là Colab GPU.

Code tạo kho chỉ ghi nhãn `bge-m3`. Revision đầy đủ được tìm thấy trong cache là `5617a9f61b028005a4858fdac845db406aefb181`, nhưng chưa có bằng chứng xác nhận revision của vector đã lưu trong DB. Đánh dấu giới hạn này khi chốt kết quả. Adapter và notebook dùng checkpoint trên, CLS pooling, module Normalize, giới hạn 8.192 token và 1.024 chiều. Notebook kiểm checksum weights và các file tokenizer/cấu hình của snapshot.

## Tạo và kiểm cache Colab

1. Nếu cần tái tạo hai tệp đầu vào từ dev đã phát hành, dùng lệnh sau với một thư mục mới.

   ```powershell
   python -B research/scripts/e3_embedding_cache.py prepare --folder research/data/e3_colab_dev_inputs
   ```

2. Mở `research/notebooks/e3_bge_m3_colab_dev.ipynb` trên Colab, chọn GPU, tải lên `dev_e3_input_only.jsonl` và `dev_e3_input_manifest.json` từ thư mục trên rồi chạy các cell theo thứ tự. Notebook kiểm đúng SHA và schema input-only của 50 câu dev trước khi nạp checkpoint. Dành khoảng 2,3 GB tải về cho weights và thêm dung lượng cho dependencies. Lưu ZIP và SHA-256 notebook in ra. Trước khi giải nén, kiểm SHA-256 của ZIP tải về bằng `Get-FileHash -Algorithm SHA256`.
3. Giải nén vào `research/data/e3_colab_vectors`, sau đó chạy kiểm định và adapter ở một cửa sổ PowerShell.

   ```powershell
   $cache = 'research/data/e3_colab_vectors'
   python -B research/scripts/e3_embedding_cache.py check --folder $cache
   python -B research/scripts/e3_embedding_cache.py serve --folder $cache
   ```

Adapter bind loopback và khóa từng vector theo SHA-256 của UTF-8 và so khớp cả chuỗi. Cache miss trả lỗi 422. Không chỉnh sửa kho vector PostgreSQL. Để thử local khi đủ RAM, chạy `python -B research/scripts/e3_embedding_cache.py serve-local --snapshot <đường-dẫn-snapshot-pinned>` rồi dùng `--local-encoder` thay cho `--cache` khi tạo cấu hình. Cold start và thời gian encode GPU Colab được ghi riêng. Latency của batch qua cache gồm tra cache, truy xuất DB, sinh đáp án và HTTP. Báo đây là latency với embedding tính trước, không dùng làm latency end-to-end của hệ thống encode trực tuyến.

## Smoke dev sau khi Vi xác nhận Dashboard

Dùng cùng `command-a-plus-05-2026` cho hai phương pháp. Mỗi phương pháp smoke 9 lượt endpoint, tổng 18. Batch chính thêm 100 lượt endpoint. Provider có thể được gọi ít hơn do SQL hoặc truy xuất không có dữ liệu. Dùng một tiến trình meter cho cả hai giai đoạn để giới hạn chung không vượt 118 lượt. Nếu Dashboard chỉ đủ cho smoke, đặt cap 18 và dừng sau smoke. Xác nhận tier miễn phí, quota còn lại và quyền dùng đúng model trước khi bắt đầu.

Trong cửa sổ dành riêng cho backend, nạp `DATABASE_URL` của role `e3_runner` trên clone loopback và `COHERE_API_KEY` qua cấu hình cục bộ đã được duyệt. Không ghi giá trị vào lệnh, báo cáo hoặc tệp config. Đặt `$confirmedRemaining` thành số lượt miễn phí đã xác nhận, `$cap` thành 18 hoặc 118 và `$approvalReference` thành ghi chú xác nhận không chứa bí mật.

```powershell
$cache = 'research/data/e3_colab_vectors'
$run = 'research/data/e3_m2_m4_ready'
python -B research/scripts/e3_rag_config.py --cache $cache --output-dir $run --free-quota-reference $approvalReference --free-remaining $confirmedRemaining --attempt-cap $cap
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được cấu hình dev' }
$env:E3_DEV_CONFIG = (Resolve-Path "$run/m2_m4_dev_config.json").Path
$env:E3_PROVIDER_METER_LOG = Join-Path (Resolve-Path $run).Path 'provider_attempts.jsonl'
$env:E3_FREE_QUOTA_REFERENCE = $approvalReference
$env:E3_COHERE_FREE_REMAINING = "$confirmedRemaining"
$env:E3_COHERE_ATTEMPT_CAP = "$cap"
$env:E3_PROVIDER_APPROVAL = 'cohere-dev-free-only'
$env:DEBUG_PROMPT_LOG = '0'
$env:NORMALIZE_VN = 'true'
$env:LOOKUP_NORMALIZE = 'rule_based,modular_rag'
node research/scripts/e3_rag_dev_bootstrap.cjs
```

Khi bootstrap báo sẵn sàng, chạy ở cửa sổ khác.

```powershell
$run = 'research/data/e3_m2_m4_ready'
$cfg = "$run/m2_m4_dev_config.json"
foreach ($model in 'naive_rag','modular_rag') {
    python -B research/scripts/e3_http_batch.py run --config $cfg --split dev --model $model --dev-smoke-size 9 --output-dir "$run/smoke_$model" --authorize-qa-logs --stop-on-api-error
    if ($LASTEXITCODE -ne 0) { break }
}
Invoke-RestMethod http://127.0.0.1:3102/api/v1/e3-budget
```

Meter ghi lượt dispatch trước khi gửi và tình trạng sau dispatch, không ghi nội dung câu hỏi. Mỗi câu chỉ có tối đa một lượt dispatch, không retry qua SDK. Khoảng cách giữa các lượt tối thiểu 3,4 giây. Lỗi 401, 402, 403, 429 hoặc trạng thái truyền tải không rõ khóa các lượt tiếp theo. Không chạy batch 50 nếu smoke chưa đạt hoặc quota còn lại dưới số lượt dự phòng.

Khi smoke đạt và đủ ngân sách cho tối đa 100 lượt dispatch bổ sung, dùng cùng tiến trình và cấu hình, bỏ `--dev-smoke-size` và đổi đầu ra thành `"$run/dev50_$model"`. Giữ log trong vùng git ignore. Cấu hình này chỉ dành cho dev và adapter chỉ phục vụ đúng 50 câu dev.

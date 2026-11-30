# Kiểm chứng E1, E2 và E3 ngày 30/11/2026

Đọc worktree detached `../VNAB-MRC-REVIEW` tại `d00352734f9705f54df1bc412f580accb32fef98`. Commit dataset liền trước là `edd01fd30d0e1baff5b50bee38e85fabbe41769b`. SHA‑256 ZIP VNAB v1.0 là `e1317a5d27d85426f1e22a0efdb695aacd335a77d79ae9ddd918dd86fa6651ee`. Worktree nguồn dùng để đọc. Các kết quả đối chiếu được lưu riêng trong thư mục này.

## E1 — ViBidLQA

| Lần chạy | Số câu | EM (%) | Token F1 (%) |
|---|---:|---:|---:|
| Pilot baseline | 20 | 5,00 | 61,14 |
| Pilot fine-tuned, epoch 1 | 20 | 20,00 | 75,10 |
| FULL dev baseline | 482 | 11,00 | 56,90 |
| FULL dev checkpoint epoch 2 | 482 | 21,99 | 69,93 |
| FULL test chính thức baseline | 603 | 15,42 | 59,50 |
| FULL test chính thức checkpoint epoch 2 | 603 | 30,02 | 71,85 |

Tái tính theo công thức notebook và so từng dòng với EM/F1 đã lưu. Kiểm tập ID FULL 1.928 train, 482 validation, 603 test, không trùng ID giữa split. ID và cặp question/gold khớp trước và sau fine-tuning trên từng split. Các tệp chung giữa hai ZIP FULL giống từng byte. Việc đọc test ở mục này chỉ áp dụng cho prediction **ViBidLQA** đã lưu và phục vụ tái tính metric gốc.

Bốn notebook gồm E1 baseline, E2 smoke, E1 fine-tuning và E2 fine-tuning. E1 ghi dataset `ntphuc149/ViBidLQA_v1` revision `dc439e1344ec6a55a36027f1868b36d93eec840d`. Baseline và cấu hình fine-tune đều ghi `deepset/xlm-roberta-base-squad2` revision `a5fab9908c8d856e8c583fd41ba6d92444e46477`, tokenizer fast, seed 42. Pilot baseline chạy CPU. Fine-tune chạy Tesla T4 FP16 với GradScaler khởi tạo 1024, batch 2, tích lũy 4, AdamW LR cố định 2e-5, weight decay 0,01, clip 1,0, độ dài 384, stride 128. Pilot train 100 câu và 13 step thành công. FULL 760/762 step thành công qua ba epoch, lần lượt 252, 254, 254. Tiêu chí dev F1 rồi EM rồi epoch sớm nhất chọn epoch 2. ZIP ghi digest checkpoint; thiếu tệp nhị phân weights để kiểm lại digest checkpoint hoặc tái lập suy luận. Revision dataset và checkpoint nền là thông tin được ghi trong cấu hình.

## E2 — VNAB MRC dev với gold context

| Phương pháp | N | Strict EM/F1 (%) | Normalized EM/F1 (%) |
|---|---:|---:|---:|
| Baseline zero-shot | 37 | 0,00 / 54,51 | 59,46 / 75,26 |
| Fine-tuned epoch 1 | 37 | 0,00 / 67,34 | 100,00 / 100,00 |
| Context-only baseline | 37 | 100,00 / 100,00 | 100,00 / 100,00 |

Strict tái hiện notebook: NFC, chữ thường, gộp khoảng trắng và giữ dấu câu. Normalized dùng cùng quy tắc và thay các ký tự thuộc nhóm dấu câu Unicode bằng khoảng trắng. Hai cột đều giữ dấu tiếng Việt và dùng token F1 đa tập. Cả 37 prediction fine-tuned khớp tên đơn vị sau NFC, gồm **một khoảng trắng đầu và một dấu chấm cuối** so với gold đã chuẩn hóa NFC. Sau trim, dấu chấm cuối là khác biệt duy nhất. Cả ba epoch có cùng điểm dev. E2 chọn epoch 1. Log FP16 có 48 optimizer update, 16 mỗi epoch, 0 bước bỏ. Cấu hình LR/batch/accumulation/seed giống E1 FULL, 3 epoch. Locked manifest ghi `test_loaded: false` và digest checkpoint, các thành viên ZIP chung giống từng byte. Chưa xác minh lại digest của weights ngoài ZIP.

ID và thứ tự split khớp đúng 126 train, 37 dev trong ZIP phát hành. Câu hỏi, gold và tọa độ prediction trên context NFC khớp. Hai token audit có đủ 163 ID, tọa độ Unicode và text span đúng; 163/163 biên token khớp sau NFC/trim.

Baseline đọc **chỉ context** rồi lấy cụm sau lần xuất hiện đầu tiên của “có tên gọi là” đến dấu chấm, chấm phẩy hoặc ngắt dòng. Gold chỉ dùng sau suy luận để chấm. Quy tắc đạt 126/126 train và 37/37 dev; cả 163 đều T1. Đây là bằng chứng dấu hiệu shortcut có thể giải toàn bộ train/dev và điểm dev cao chưa đủ để quy kết cho khả năng hiểu câu hỏi. Chưa xác định mô hình thực tế dùng shortcut ở mức nào. Quy tắc được thiết kế sau khi xem cấu trúc context VNAB train/dev.

## E3 — dev có cấp tỉnh theo nhãn

| Phương pháp | HTTP 200 | No-answer | Mean / p50 / p95 (ms) | Dòng có token |
|---|---:|---:|---:|---:|
| Rule-based | 50/50 | 1 | 32,24 / 33,58 / 50,10 | 0 |
| Naive RAG | 50/50 | 3 | 2.106,51 / 1.947,07 / 3.628,86 | 50 |
| Modular RAG | 50/50 | 1 | 68,69 / 32,01 / 45,19 | 1 |

150 cặp (ID, phương pháp) duy nhất, 150 ID log riêng. CSV, JSONL, summary và review blank nhất quán. ID và câu hỏi khớp dev phát hành, gold ở review blank khớp cả action, thực thể, quan hệ, nghị quyết và điều khoản. 24 dòng gold answer khác dạng tổ hợp Unicode, khớp sau NFC. p95 dùng nearest-rank. Thời gian là client wall-time, tuần tự, khoảng cách cấu hình 15 giây, không có warm-up kiểm soát. Runner không retry; số retry bên trong backend/provider không xác định từ artifact. Số dòng có token là quan sát từ response.

**FAIL điều kiện question-only.** Runner lấy `province` từ QA dev để dựng payload `province_code` cho 49/50 câu mỗi phương pháp (147/150). Câu ngoài phạm vi bỏ trường này. Payload còn có question, method và provider, không truyền context hoặc gold answer. Xếp E3 này vào điều kiện **province-assisted**. Giữ M1 cũ ở bảng khác.

Manifest chọn Gemini và code khớp hash cấu hình `gemini-3.5-flash-lite`; response không kèm revision provider để xác minh ngay tại thời điểm chạy. Cả sáu hash nguồn khớp, hash runner khớp sau quy CRLF về LF. Manifest ghi `git_dirty: true`. Từ code, M1 dùng SQL structured lookup. M2 vector top 5, lọc similarity > 0,4. M4 ưu tiên SQL, fallback lấy top 5 keyword và top 5 vector rồi RRF k=60, lấy top 5 hợp nhất. M2/M4 dùng chung prompt hệ thống yêu cầu căn cứ pháp lý, giới hạn hai câu và trả mã thiếu dữ liệu khi context không đủ. Không có reranker trong hai phương pháp; ngưỡng reranker 0,9/0,45 thuộc M3. Runtime flags chuẩn hóa/router, prompt đã render, revision embedding và fingerprint kho truy hồi không nằm trong manifest. Chưa đủ bằng chứng để tái lập chính xác deployment. Coverage và latency ở đây là số mô tả, accuracy chờ chấm.

## Chấm độc lập

Mở `E3_dev_review_Vi.csv`, bản sao byte-for-byte của blank. Giữ nguyên các cột đầu, ID, thứ tự và mọi giá trị ngoài Q–W.

| Cột | Chấm |
|---|---|
| Q · Action | Hành động đáp ứng yêu cầu gold |
| R · Entity | Thực thể hoặc số đếm đúng |
| S · Relation | Quan hệ đúng và đủ |
| T · Source text | Câu trả lời nêu đúng căn cứ |
| U · Source metadata | Metadata nguồn hỗ trợ câu trả lời |
| V · Overall | Áp rubric strict đã thống nhất |
| W · Notes | Giải thích điểm 0 hoặc trường hợp khó |

Điền 1 nếu đạt, 0 nếu không đạt, để trống trường không áp dụng. Với gold `clarify` hoặc `abstain`, chỉ chấm Q và V, có thể ghi chú W. Bản preliminary chưa được đọc.

```powershell
python -B research/verification_2026-11-30/review_agreement.py --vi research/verification_2026-11-30/E3_dev_review_Vi.csv --thu '<phiếu đã chấm độc lập của Thư>' --out '<thư mục riêng mới>'
```

Tính tỷ lệ đồng thuận và Cohen’s κ theo từng cột trên cặp nhãn cùng áp dụng. Báo riêng số cặp cả hai bỏ trống, số cặp một phía bỏ trống và danh sách bất đồng. Nếu κ không xác định do thiếu cặp hoặc nhãn suy biến, xuất null.

## Lệnh E3 cho test sau khi khóa cấu hình và rubric

Điều kiện chạy gồm dev question-only đạt, fingerprint kho truy hồi và schema log đã đo, cấu hình có trạng thái locked và các tham chiếu phê duyệt riêng về ghi log và provider test. Dùng backend nghiên cứu cách ly hỗ trợ test đã được phê duyệt, không dùng bootstrap dev-only. `$cfg`, `$privateTest`, `$privateRuns` và annotations trỏ đến đường dẫn riêng đã duyệt. Không dùng runner province-assisted của Thư để chạy test question-only.

```powershell
foreach ($split in 'main','challenge') {
    foreach ($model in 'rule_based','naive_rag','modular_rag') {
        $path = Join-Path $privateRuns "$split/$model"
        python -B research/scripts/e3_http_batch.py run --config $cfg --split $split --model $model --private-test-dir $privateTest --output-dir $path --authorize-qa-logs
        if ($LASTEXITCODE -ne 0) { throw "E3 failed: $split/$model" }
    }
}
# Sau khi có annotation riêng cho split/phương pháp cần chấm
python -B research/scripts/e3_http_batch.py grade --split $split --private-test-dir $privateTest --run-dir $path --annotations $annotations --output-dir "$path-score"
```

E2 test MRC cần checkpoint đã kiểm digest và một entry point suy luận chỉ nhận ID, question, context, xuất prediction riêng rồi mới chấm bằng gold cùng metric đã khóa. Notebook E2 trong commit hiện khóa theo dev, thiếu runner suy luận test và chưa có checkpoint nhị phân đã đối chiếu. **BLOCKED** cho lệnh thực nghiệm E2 test dùng trực tiếp.

## Kiểm thử và trạng thái

- **PASS** tái tính prediction E1/E2, audit 163 mẫu E2, baseline context-only, cấu trúc và latency 150 dòng E3, kiểm phiếu blank và fixture κ.
- **FAIL** E3 theo giao thức question-only.
- **BLOCKED** kiểm digest checkpoint nhị phân, chứng thực fingerprint E3 và runtime flags.
- **NOT RUN** chấm thật, đồng thuận thật, training, API và test VNAB.

Lệnh audit có thể lặp lại với thư mục đầu ra mới: `python -B research/verification_2026-11-30/audit_saved.py --worktree ../VNAB-MRC-REVIEW --out <thư-mục-đã-tạo>`. Chi tiết số liệu ở `audit_results.json`.

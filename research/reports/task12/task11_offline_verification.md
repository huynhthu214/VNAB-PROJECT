# Kiểm chứng offline Task 11 và bằng chứng cho Task 12

Ngày 30/11/2026. Worktree `VNAB-MRC-REVIEW` sạch trước và sau khi fast-forward từ `1b5121c` tới `6d8255ececd1ae8bb73703d2e8957e77ffdd2349`. Ba commit mới: `48d1dbb`, `939fb3b`, `6d8255e`. Thay đổi gồm 33 tệp thêm mới và không đổi dataset. Dùng `git diff --name-status 1b5121c..6d8255e` để lấy danh sách đầy đủ. Báo cáo và [số liệu tái tính](offline_verification.json) được lưu cục bộ, chưa commit. Không mở test VNAB, không gọi API và không kết nối DB.

## E3 — consensus dev

Đối chiếu rubric v1.0, decision record, blank, bản Vi đã xác nhận, bản gốc và bản checked của Thư, consensus draft/final, agreement, disagreements và các bảng/biểu đồ trong `research/reports/E3/evaluation/` của worktree review.

- **PASS nội dung.** Consensus final đủ 150 cặp ID/phương pháp duy nhất. A–P khớp blank; so hai phiếu áp dụng quy đổi CRLF → LF trong ô. Q–U và ghi chú được lưu trong consensus; Overall gốc của hai phiếu xuất riêng. Bản Vi giữ nguyên digest. Bản Thư gốc và bản hiệu chỉnh tồn tại riêng; bản gốc là TSV có dấu hỏi thay ký tự tiếng Việt, không giải mã được như UTF‑8. Chỉ tính agreement từ hai phiếu đã hiệu chỉnh/xác nhận có hỗ trợ AI.
- **FAIL truy vết byte.** SHA-256 bản blank Git là `7e9b422d…`, bản Thu_checked là `cea45b78…`; hai digest ghi trong rubric và decision record vẫn không khớp khi thử LF hoặc CRLF. Các digest của phiếu Vi, agreement và disagreements khớp. Cần xác nhận chính xác file tham chiếu trước khi ký khóa.
- Action đồng thuận 150/150. Entity/Count, Relation, Source Text và Source Metadata mỗi cột đồng thuận 144/144, sáu N/A ở cả hai phía. Cả năm cột có κ = 1 vì đều quan sát được hai nhãn. Khi cả hai phía chỉ có cùng một nhãn hoặc không có cặp áp dụng, κ không xác định, ghi N/A. Đã thử hai ca suy biến bằng fixture.
- Overall đồng thuận 104/150 = **69,33%**, κ = **0,16444660**. Ma trận có 97 cùng 1, 7 cùng 0, 46 Thư 1/Vi 0 và 0 chiều ngược lại. Kiểm khớp từng ID bất đồng. Cả 46 là Naive RAG đạt Q–T nhưng U=0 vì metadata chỉ có synthetic nội bộ. Hai phiếu dùng công thức Overall khác nhau.
- ASA là Q–T, LMSA là Q–U; clarify/abstain chỉ tính Action. Tái tính đúng ba bảng theo phương pháp (3 dòng), loại (27), tỉnh/thành (27), gồm mẫu số và N/A từng tiêu chí. Đối chiếu trực quan cả ba PNG với bảng khớp.

| Phương pháp | ASA bổ trợ | LMSA chính |
|---|---:|---:|
| Rule-based | 48/50 · 96% | 48/50 · 96% |
| Naive RAG | 47/50 · 94% | 1/50 · 2% |
| Modular RAG | 48/50 · 96% | 48/50 · 96% |

Chọn Rule-based cho demo theo quyết định nhóm, dựa trên điểm ngang Modular RAG và đường chạy đơn giản hơn. Median/p95 client latency trên lần chạy đã lưu là 33,58/50,10 ms đối với Rule-based và 32,01/45,19 ms đối với Modular RAG. Không dùng số này để nói Rule-based nhanh hơn Modular theo median hoặc p95. Rule-based có mean thấp hơn trong lần chạy này (32,24 so với 68,69 ms). E3 là province-assisted: 49/50 câu mỗi phương pháp nhận tỉnh biết trước. Tách main/challenge khi báo cáo và ghi rõ phạm vi tỉnh được cung cấp.

## E2 — kiểm chứng bản lưu Notebook 05

Artifact đã đọc: `research/05_E2_AdminQA_Independent_Test.ipynb`, `research/reports/E2/E2_test_prelock.json`, `research/reports/E2/full/vnab_20261127_151306_locked_results.zip`, `research/scripts/grade_e2_test.py`. ZIP và locked manifest khớp digest. Notebook và grader khớp digest sau đưa bản checkout về LF. Output lưu trong notebook ghi **74/74 prediction dev tái lập (0 khác biệt)** và **6/6 file checkpoint M2 MATCH**. Đây là bằng chứng lưu từ lần chạy của Thư. ZIP prediction tái lập và weights M2 không có trong worktree để kiểm byte độc lập, lượt này không nạp model.

Baseline M1 là XLM-RoBERTa SQuAD2 revision `a5fab9908c8d856e8c583fd41ba6d92444e46477`, M2 epoch 1 theo locked manifest, seed 42. Nhánh inference test kiểm schema và hash input, đưa question/context vào reader; gold được chấm riêng sau khi nhận ZIP prediction. Grader hiện chỉ tính **Strict** NFC, chữ thường, gộp khoảng trắng, giữ dấu câu và dấu tiếng Việt; hard-code M1/M2 và 58 dự đoán. Quy tắc **Normalized** đã tái tính trên dev bằng thay dấu câu Unicode bằng khoảng trắng và giữ dấu tiếng Việt. Pipeline test chưa áp dụng Normalized hoặc reader thứ ba. Context-only đã có quy tắc cố định từ train/dev: lấy cụm sau lần đầu “có tên gọi là”, dừng tại dấu chấm, chấm phẩy hoặc xuống dòng. Đạt 126/126 train và 37/37 dev. Notebook 05 và grader hiện chưa nối context-only vào luồng test. Đóng băng đúng hàm và contract chấm trước khi tiếp xúc test. Không có bằng chứng rằng nhánh test từng chạy trong các artifact này.

## E3 — hồ sơ runtime, restore và runner

Artifact đã đọc: `E3_config_snapshot.json`, `E3_execution_lock_template.json`, `E3_prelock_summary.json`, `E3_runtime_evidence*.json`, `E3_database_restore_evidence.json`, `database_inventory.csv`, `database_snapshot.sha256`, `embedding_environment.txt`, `runner_offline_check.txt` và ba script collector/restore cùng hai runner E3 trong `research/scripts/`.

- **PASS hồ sơ lưu sẵn:** 9/9 source hashes (8 raw, runner dev khớp LF). Tái tính fingerprint từ JSON canonical của tám bảng, khớp runtime, lock và restore. Cả 8 bảng khớp số dòng và digest live/restore/reference. Restore artifact ghi qua đối chiếu index definitions, server version, extensions và `qa_logs` rỗng. Cấu hình dump loại dữ liệu của `public.qa_logs`, bảng vẫn có schema. Dump không có trong worktree, chưa tự kiểm byte hoặc restore lại. Tám bảng gồm 3.298 chunks của snapshot này; không có fingerprint dev lịch sử để chứng minh dùng cùng kho.
- **PASS bằng chứng được lưu, chưa xác nhận tiến trình live:** hồ sơ ghi health OK/DB connected và startup `NORMALIZE_VN=true`; probes đọc env của tiến trình collector. DB inventory ghi embedding BGE-M3 1.024 chiều. Cache revision không chứng minh revision thực sự đã nạp hoặc revision sinh vector cũ. Hồ sơ restore so index definitions, chưa kiểm HNSW vật lý hay execution plan.
- **PASS offline check thực chạy:** runner gốc và guarded đều đạt 15/15 mock payload trên dev, kiểm loại trường gold, ngoài phạm vi và lỗi 503 giả. Chạy từ bản LF tạm vì Git Windows checkout CRLF làm byte guard từ chối runner dev. Hash khóa của runner/collector và hồ sơ cũng đối chiếu theo LF. Dùng checkout giữ LF cho các tệp có hash trước lần chạy chính thức.
- **PASS qua đọc code:** guarded kiểm schema đúng bốn trường, số lượng 76/24 và ID trùng, tách main/challenge, đối chiếu input hash và dev overlap, kiểm lock và fingerprint trước/sau. Sau mismatch cuối lượt, manifest đánh dấu không hợp lệ. Ghi status/response gốc/token/latency/qa_log_id; client không retry và không đọc gold để chạy lại câu sai. Thiếu kiểm hoàn tất bằng phép so tập cặp ID/phương pháp riêng sau vòng lặp. Retry backend/provider chỉ được ghi chú, chưa có số lượt đo thực tế.
- **BLOCKED khóa E3:** runner gọi endpoint cố định loopback cổng 3000; health và probe không chứng minh chính tiến trình HTTP đang gắn với clone nghiên cứu. Collector đọc `backend/.env` và đối chiếu container cố định, vì thế không chạy collector lượt này. Cần ràng buộc tiến trình backend và role ghi log với DB clone, trước khi cho phép POST. Runner kiểm tham chiếu phê duyệt ngân sách và số lượt endpoint tối đa 228/72, nhưng không đếm provider retry hoặc dừng theo chi phí. Khi gặp API errors, runner lưu và báo cuối lượt. Trần **50.000 VNĐ** là đề xuất cần Thư xác nhận khả thi. Nhóm đồng ý dùng Gemini sau khi chốt model/quyền/ngân sách; chưa có phê duyệt thực thi. Model alias được lưu, revision provider chưa xác nhận.

## Bằng chứng trích cho Task 12

| Nội dung | Số có thể trích | Artifact tại worktree review |
|---|---|---|
| E1 ViBidLQA FULL test, 603 mẫu | Baseline EM/F1 15,42/59,50%; epoch 2 đạt 30,02/71,85% | `research/reports/E1/full/full_20261127_143558_official_results.zip`, `research/verification_2026-11-30/audit_results.json` |
| E2 VNAB dev, 37 mẫu | Strict baseline 0/54,51%; M2 0/67,34%. Normalized baseline 59,46/75,26%; M2 100/100% | `research/verification_2026-11-30/verification_report.md`, E2 locked ZIP, Notebook 05 |
| Shortcut learning | Context-only đạt 126/126 train, 37/37 dev, cả 163 đều T1. Điều này không xác định mô hình thực tế dùng dấu hiệu ở mức nào | `research/verification_2026-11-30/audit_saved.py` và token audit E2 |
| Consensus và lựa chọn demo | Bảng ASA/LMSA, quy tắc nguồn synthetic, 104/150 agreement Overall | `research/reports/E3/evaluation/` gồm rubric, final, agreement, bảng và ba PNG |
| Khả năng tái lập | Digest 9 nguồn; 8 bảng đồng nhất theo hồ sơ; vector 1.024 chiều; giới hạn runtime/revision | E3 runtime, restore và prelock summary trong `research/reports/E3/` |

## Phải hoàn thành trước khi khóa

| Điều kiện | Trạng thái |
|---|---|
| Giao thức province-assisted, rubric v1.0, LMSA chính/ASA bổ trợ, Rule-based cho demo | Đã thống nhất về hướng; cần đối chiếu lại hai digest phiếu trong hồ sơ |
| E2 baseline, fine-tuned và context-only | Cần tích hợp nhánh thứ ba và scorer Strict/Normalized trước khi mở test; kiểm weights thực ở môi trường chạy |
| E3 clone nghiên cứu và chỉ ghi log ở clone | Cần xác minh endpoint thực, role và fingerprint; kiểm dump theo digest tại máy có artifact |
| Gemini | Chốt model, quyền gọi và chi phí; Thư xác nhận trần 50.000 VNĐ khả thi và cách giám sát/dừng |
| Split và input-only | Hai thành viên xác nhận manifest riêng, schema, SHA-256 và cách tách main/challenge |
| Chữ ký thực nghiệm | Hai thành viên duyệt cấu hình cuối; hồ sơ hiện PRE_LOCK, chưa LOCKED |
| Test VNAB, live API, model inference, training, restore mới | NOT RUN |

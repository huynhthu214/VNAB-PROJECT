# Task 11 — kiểm chứng, khóa test và thiết kế đánh giá

## Trạng thái kiểm chứng

Vi xác nhận các quyết định có hỗ trợ AI sau đối chiếu ID đầy đủ, hash và các trường hiển thị. Đã ghi nhận lúc 23:06:18 ngày 26/11/2026, UTC+7. Test chính có 45 verified và 31 pending, challenge có 19 verified và 5 pending. 29 MRC test chính đều verified theo review hiện tại; bộ test tổng thể vẫn chờ khóa. Các file chi tiết nằm ngoài repo.

Check-only đạt trên 100 dòng. Đã so 36 đề xuất tọa độ với SHA-256 TXT nguồn, Unicode offset và ranh giới điều/khoản. 33 mẫu đủ căn cứ cho mọi mapping, được bổ sung `article_clause` và `provenance.evidence.legal_support`, giữ context mapping và hash mới pending. Ba mẫu main còn thiếu căn cứ cho ít nhất một thực thể cũ trong đoạn được đề xuất. Tên đó chỉ xuất hiện ở phần đích. Giữ nguyên hash, câu hỏi, đáp án và nhãn pending ở ba dòng này. Cần kiểm chứng lại nguồn pháp lý hoặc mapping trước khi chốt. Đây là lỗi về mức phủ bằng chứng, chưa phải kết luận đáp án sai.

Đã chạy lại schema, span v1.1, định danh, gold relations, số đếm và tập quan hệ đầy đủ, checksum bốn tệp train/dev đã phát hành, cách ly hai pool, trùng câu/context và khoảng pháp lý. Không phát hiện overflow hoặc giao bằng chứng với train/dev hay giữa hai pool. Sàng lọc lại hai benchmark lịch sử và pilot cũ chưa nhận diện thêm 110 lượt. Challenge vẫn có tín hiệu lịch sử và báo riêng. [Giới hạn của rà leakage](task11_leakage_summary.md)

## Bảng định sẵn cho lần đánh giá

Mốc dưới đây là **số mẫu ứng viên hiện tại**. Thay bằng số đã khóa nếu số lượng thay đổi. Không điền metric trước khi có dự đoán.

| Thiết lập | Phiên bản hoặc strata | Câu hỏi | Nhóm | Chỉ số cần điền | Trạng thái |
|---|---|---:|---:|---|---|
| MRC có gold context | Baseline trước fine-tune | 29 | 23 | EM/F1 theo câu, EM/F1 macro theo nhóm | NOT RUN |
| MRC có gold context | Sau fine-tune | 29 | 23 | EM/F1 theo câu, EM/F1 macro theo nhóm | NOT RUN |
| MRC có gold context | T1, trước và sau | 23 | 23 | EM/F1 theo câu, EM/F1 macro theo nhóm | NOT RUN |
| MRC có gold context | T7 không dấu, trước và sau | 6 | 6 | EM/F1 theo câu, EM/F1 macro theo nhóm | NOT RUN |
| E3 end-to-end | Full QA chính, từng phương pháp | 76 | 38 | Entity/relation/citation F1, action/count exact, coverage, mean/p95 latency | NOT RUN |
| E3 end-to-end | Full QA challenge, từng phương pháp | 24 | 12 | Cùng contract với Full QA chính, báo bảng riêng | NOT RUN |

Token metric MRC xử lý cả gold và prediction bằng cùng NFC, casefold, thay dấu câu Unicode bằng khoảng trắng và tách token theo khoảng trắng. Giữ dấu tiếng Việt trong metric chính; T7 làm câu hỏi không dấu, vẫn giữ chuẩn đáp án gốc. EM dùng dãy token đầy đủ và token F1 dùng giao đa tập. Báo trung bình theo câu và macro với trọng số bằng nhau cho mỗi nhóm. Với bảng T1/T7, nhóm được tính trong từng strata; nhóm có thể xuất hiện ở cả hai. Lưu prediction gốc, số mẫu, checkpoint/hash, version, seed và cấu hình. Tách E3 question-only với MRC gold context.

## Quy trình khóa sau xác nhận cuối

1. Vi dùng bảng before/after và hai CSV chờ review trong thư mục riêng để xác nhận 33 hash mới. Ba mẫu trong bảng blocker cần căn cứ đủ trước khi xuất lại hàng review. Nếu không có căn cứ, Vi quyết định loại mẫu hoặc sửa phạm vi; ghi lại hạng mục và kiểm lại số lượng. Không dùng kết quả dự đoán để quyết định.
2. Khi mọi dòng pending của bản chuẩn đã có approve tương ứng với ID/hash cập nhật, đặt các quyết định vào `main_review_confirmed.csv` và `challenge_review_confirmed.csv` cạnh `*_qa_enriched.jsonl` ở một thư mục riêng. Nếu còn blocker, stage khóa sẽ từ chối ghi tập cuối. Giữ bản ứng viên và audit cũ nguyên vẹn.
3. Dùng `review_private_test.py freeze --reservation <file-riêng> --input <thư-mục-enriched-riêng> --output <thư-mục-release-riêng> --reviewer <người-duyệt-và-phương-pháp> --reviewed-at <ISO-8601-có-múi-giờ>`. Lệnh kiểm lại hash, căn cứ, scope, overlap và trạng thái verified rồi mới ghi Full QA chính, MRC chính, Full QA challenge, gold, manifest, statistics, validation và checksum. Challenge chưa có MRC. Không ghi dữ liệu test vào repo.
4. Khóa cấu hình phương pháp trên dev. Vi giữ gold và manifest riêng. Mục tiêu khóa tập trước 18:00 thứ Sáu 27/11; đánh giá Chủ nhật chỉ khi nhãn, checkpoint và môi trường đã chốt.

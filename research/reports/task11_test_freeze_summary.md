# Task 11 — test v1.0 đã khóa

Thời điểm khóa **23:40:47 ngày 26/11/2026, UTC+7**. Vi giữ toàn bộ dữ liệu, gold, audit, manifest, checksum và bản input-only trong vùng riêng. Báo cáo này chỉ công bố số liệu tổng hợp.

| Tập | Full QA verified | Nhóm Full QA | MRC verified | Nhóm MRC |
|---|---:|---:|---:|---:|
| Chính | 76 | 38 | 29 | 23 |
| Challenge | 24 | 12 | 0 | 0 |
| Tổng | 100 | 50 | 29 | 23 |

MRC chính có 23 T1 và 6 T7 không dấu. Challenge dùng Full QA. Có 0 pending và 0 rejected trong bản khóa.

## Nghiệm thu

- Đã chạy check-only trước khi import, kiểm đủ 36 quyết định cuối theo ID đầy đủ, hash và các trường hiển thị. Ba mẫu từng bị chặn đã được kiểm lại bằng nguyên văn TXT, tọa độ Unicode, checksum và đủ mapping. So với bản audit trước, thay đổi nội dung của 36 mẫu giới hạn ở điều khoản và căn cứ pháp lý. 64 mẫu đã verified và audit của chúng được giữ nguyên.
- PASS cho schema Full QA/MRC, 100 ID duy nhất và hash, 29 span, provenance, gold, tính đủ mapping, căn cứ pháp lý, cách ly hai pool, đối chiếu QA/MRC train/dev, kiểm bằng chứng trùng hoặc chồng lấn và membership theo reservation đã khóa. Đã đọc lại 15 file payload và đối chiếu SHA-256. Hai ZIP phát hành và snapshot nguồn giữ nguyên.
- Bản input-only MRC chỉ có `id`, `question`, `context`. Bản input-only E3 chính và challenge chỉ có `id`, `question`. Đã xác nhận chính xác tập trường và tính nhất quán theo ID. Gold và audit phục vụ bộ chấm, giữ riêng khỏi đầu vào suy luận.
- Kiểm chứng có hỗ trợ AI, do Vi xem xét và xác nhận. Chưa có đánh giá nhãn độc lập bởi nhiều chuyên gia. Có 110 lượt lịch sử chưa nhận diện nhóm. Challenge có tín hiệu lịch sử và phải báo cáo riêng. Các kiểm tra hiện tại không đủ để tuyên bố độc lập tuyệt đối.
- **NOT RUN** cho suy luận MRC, E3 hoặc chạy backend trên test. Chưa chuyển dữ liệu test cho Thư. Giai đoạn xây dựng dataset kết thúc tại bản khóa này.

## Trước khi chạy Chủ nhật 29/11

1. **E1 — Thư.** Chốt phiên bản dataset ngoài, split, checkpoint baseline, cấu hình, tokenizer, seed và log dev. Báo EM/F1 theo giao thức E1 đã thống nhất.
2. **E2 — Thư và Vi.** Khóa baseline và checkpoint fine-tuned từ dev, cùng tokenizer, cách cắt context, ngưỡng và seed. Chỉ phát bản input-only MRC sau khi khóa cấu hình. Lưu dự đoán thô và hash. Chấm EM/F1 theo câu và macro theo nhóm, báo trước/sau cùng phân tổ T1/T7.
3. **E3 — Vi.** Xác nhận môi trường có quyền sử dụng backend và chính sách log vì endpoint hiện ghi `qa_logs`. Chốt snapshot kho truy hồi, provider, prompt, phương pháp, seed và quy tắc chuẩn hóa theo dev. Retriever–reader còn phụ thuộc checkpoint của Thư. Dùng bản input-only E3 và giữ hay chấm gold ở vùng riêng. Báo chính/challenge riêng cùng coverage và latency. MRC gold context và E3 end-to-end dùng bảng kết quả riêng.

[Thiết kế đánh giá](task11_final_evaluation_plan.md) · [Hướng dẫn E3 dev](task11_e3_dev_guide.md) · [Giới hạn leakage](task11_leakage_summary.md)

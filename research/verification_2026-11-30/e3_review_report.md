# Nghiệm thu phiếu E3 dev của Vi — 30/11/2026

Kết quả này thuộc lần chạy E3 dev có cấp tỉnh từ nhãn cho 49/50 câu mỗi phương pháp. Phiếu được chấm có hỗ trợ AI, do Vi kiểm chứng và xác nhận ngày 30/11/2026. Kết quả phản ánh rubric của phiếu Vi hiện tại. Việc thống nhất rubric giữa hai thành viên còn chờ.

## Kiểm định phiếu

Giữ nguyên `E3_dev_review_Vi_suggested.csv`. Bản `E3_dev_review_Vi.csv` đã trùng từng byte với bản xác nhận, SHA-256 `d763e4f3b1ce7439f1b94d87bf92cef04e160d16e228b5f633525016b3ad8708`. Đối chiếu với blank từ worktree `d00352734f9705f54df1bc412f580accb32fef98` cho thấy A–P giữ nguyên từng giá trị và thứ tự. Đủ 150 cặp ID/phương pháp duy nhất, 50 câu mỗi phương pháp.

Q–V hợp lệ trên 150 dòng. Với 144 dòng có gold `answer`, chấm đủ Q–V; Overall đạt khi Q–U cùng đạt. Với sáu dòng `clarify` hoặc `abstain`, để trống R–U và Overall bằng Action. Không có mâu thuẫn. Câu lỗi hoặc thiếu câu trả lời vẫn nằm trong mẫu số của các tiêu chí áp dụng.

## Điểm theo phương pháp

| Phương pháp | Action | Entity/count | Relation | Source text | Source metadata | Overall |
|---|---:|---:|---:|---:|---:|---:|
| Rule-based | 50/50 | 47/48 | 46/48 | 48/48 | 48/48 | **48/50 (96%)** |
| Naive RAG | 47/50 | 46/48 | 46/48 | 46/48 | 0/48 | **1/50 (2%)** |
| Modular RAG | 50/50 | 47/48 | 46/48 | 48/48 | 48/48 | **48/50 (96%)** |

Naive RAG đạt Source text ở 46/48 câu có gold `answer`. Overall chịu tác động trực tiếp của Source metadata. Cần báo đồng thời từng tiêu chí khi dùng bảng này.

## Theo loại câu và tỉnh/thành

| Loại | Rule-based | Naive RAG | Modular RAG |
|---|---:|---:|---:|
| T1 | 37/37 | 0/37 | 37/37 |
| T2 | 3/3 | 0/3 | 3/3 |
| T3 | 0/1 | 0/1 | 0/1 |
| T4 | 2/2 | 0/2 | 2/2 |
| T5 | 1/2 | 0/2 | 1/2 |
| T6 | 2/2 | 0/2 | 2/2 |
| T7 | 1/1 | 0/1 | 1/1 |
| T8 | 2/2 | 1/2 | 2/2 |

Rule-based và Modular RAG đạt toàn bộ câu ở bảy tỉnh/thành còn lại và đạt 6/8 tại Vĩnh Long. Naive RAG trượt Overall ở tất cả câu gắn tỉnh/thành và đạt câu từ chối ngoài phạm vi. Các loại có một hoặc hai câu chỉ mang tính mô tả.

## Lỗi và lưu ý trong Notes

- **Naive RAG:** 46 dòng ghi metadata chỉ có nguồn synthetic nội bộ, hai dòng còn lại của nhóm 48 câu trả lời bị từ chối sai và thiếu đáp án, quan hệ và nguồn pháp lý. Một dòng mơ hồ nêu hai khả năng nhưng không yêu cầu làm rõ địa phương.
- **Rule-based và Modular RAG:** mỗi phương pháp có hai lượt tra ngược thiếu quan hệ, cùng liên quan Tân Thủy. Một câu chỉ nêu 1/3 quan hệ mặc dù đúng đơn vị đích. Câu còn lại thiếu hai đơn vị nguồn.
- Một lượt ngoài phạm vi ở mỗi phương pháp dùng thông báo chỉ nhắc TP.HCM. Phiếu hiện tại vẫn tính đạt Action.
- Sáu lượt T6 có ghi chú cần thống nhất Relation có áp dụng khi đầu bài hỏi số đếm hay không. Một lượt khác cần thống nhất khi nào phải nói rõ “một phần”. Phiếu hiện chấp nhận cách diễn đạt “thuộc” cho một số ánh xạ T1/T7 khi không làm sai nghĩa.

Tệp `notes_detail.csv` giữ tiêu chí trượt, ghi chú gốc và nhãn phân loại. Một dòng có thể nhận nhiều nhãn. Các nhãn lưu ý rubric không tự động tính là lỗi.

## Tệp dùng cho báo cáo

- [Theo phương pháp](e3_review/by_method.csv) · [Theo T1–T8](e3_review/by_type.csv) · [Tách T8](e3_review/by_t8_subtype.csv) · [Theo tỉnh/thành](e3_review/by_province.csv).
- [Nhóm lỗi và lưu ý](e3_review/notes_by_category.csv) · [Chi tiết notes](e3_review/notes_detail.csv) · [Biên bản kiểm định](e3_review/review_validation.json).
- Biểu đồ PNG 220 dpi theo [tiêu chí](e3_review/e3_dev_criteria.png), [loại câu](e3_review/e3_dev_by_type.png) và [tỉnh/thành](e3_review/e3_dev_by_province.png).

## Trạng thái và phần còn lại của Task 11

- **PASS** phiếu Vi, kiểm A–P, giá trị và N/A ở Q–V, Overall, tổng hợp theo phương pháp, loại câu, tỉnh/thành và biểu đồ.
- **FAIL** lần chạy đã lưu theo điều kiện E3 question-only. Ghi riêng lần chạy có cấp tỉnh.
- **NOT RUN** đối chiếu/chấm đồng thuận với Thư, API, training và test VNAB.

1. Vi và Thư xác nhận đã hoàn thành phiếu, thống nhất cách chấm nguồn synthetic ở Source metadata, Relation đối với câu đếm T6, cách diễn đạt T1/T7, quan hệ một phần và Overall. Sau đó mới so phiếu, tính tỷ lệ đồng thuận và Cohen’s κ, xem bất đồng và lưu bản rubric.
2. Nếu giao thức E3 chính thức là question-only, nghiệm thu một lần chạy dev cùng giao thức trước khi khóa. Lưu fingerprint kho truy hồi, runtime flags, phiên bản provider/model, prompt, top-k, ngưỡng, router và retry. Chờ quyền chạy và giới hạn chi phí trước mọi lượt gọi.
3. Đối chiếu digest weights và chuẩn bị entry point MRC chỉ dùng input đã khóa. Chốt metric và tách bảng MRC gold-context, E3 main và E3 challenge. Chỉ chạy test riêng sau khi rubric, cấu hình và quyền thực nghiệm đã được xác nhận.

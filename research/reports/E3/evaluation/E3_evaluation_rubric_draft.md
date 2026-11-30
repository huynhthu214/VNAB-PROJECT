# E3 — Đề xuất rubric và giao thức đánh giá

**Trạng thái: DRAFT — chưa có phê duyệt chung của Thư và Vi, chưa khóa test.**

## 1. Nguồn và kiểm chứng chéo
- Phiếu Thư đã hiệu chỉnh có hỗ trợ AI: `E3_dev_review_Thu_checked.csv`, SHA-256 `30c274c62b29a59af5029971ee9f1d88d81c5a07c7d9043ade02638e22f80d97`.
- Phiếu Vi đã xác nhận có hỗ trợ AI: `E3_dev_review_Vi.csv`, SHA-256 `d763e4f3b1ce7439f1b94d87bf92cef04e160d16e228b5f633525016b3ad8708`.
- Blank: SHA-256 `f3c9cd189946c0f436c25e701df6c6920b623b44bc9c0594ded3d094c057059b`.
- 150 cặp (id, model) duy nhất, khớp A–P sau đổi CRLF thành LF trong bộ nhớ; không thay đổi file nguồn. Một ô answer ở index 11 Naive RAG khác dạng xuống dòng.
- Q: 150/150; R–U: mỗi tiêu chí 144/144, κ=1; V: 104/150, 69.33%, κ=0.16444660. Sáu N/A được loại khi tính R–U; không có trường hợp một bên bỏ trống. Đây là đồng thuận giữa hai bản đã hiệu chỉnh/xác nhận, không phải hai phiếu mù nguyên thủy.
- 46 bất đồng V đều ở Naive RAG, do công thức Q–T so với Q–U, không có bất đồng Q–U. Không sửa phiếu ban đầu.

## 2. Quy tắc đề xuất
| Tiêu chí | Quy tắc |
|---|---|
| Q Action | Đúng hành động answer/clarify/abstain. Câu cần trả lời nhưng no_answer: Q=0. |
| R Entity/count | Đúng thực thể đích/nguồn được hỏi hoặc số lượng; thiếu/thừa/sai thực thể được yêu cầu: 0. |
| S Relation | Đúng chiều, đủ quan hệ được yêu cầu; không đánh đồng một phần và toàn bộ. T3 yêu cầu bao phủ mọi nguồn trong câu hỏi, dù tên đích đúng. |
| T Source text | Đúng số hiệu và điều/khoản khi gold cung cấp; thiếu điều/khoản gold thì đối chiếu số hiệu, ghi rõ giới hạn. Không chấp nhận căn cứ sai đã xác minh. |
| U Source metadata | Metadata dẫn tới căn cứ pháp lý phù hợp, đủ các điều/khoản khi gold yêu cầu; internal://synthetic đơn thuần không đạt U dù text đúng. Nếu có liên kết nguồn pháp lý truy xuất được và phù hợp, đánh giá theo nội dung metadata, không theo tên pipeline. |
| V Overall | Báo hai chỉ số: Answer Strict = Q AND R AND S AND T; Legal Metadata Strict = Q AND R AND S AND T AND U. Đề xuất Legal Metadata Strict làm chỉ số nghiêm ngặt chính cho miền pháp lý, Answer Strict bổ sung. |

Với gold answer, điểm bắt buộc là 0/1; lỗi hoặc thiếu phản hồi vẫn thuộc mẫu số. Với clarify/abstain, chỉ chấm Q; R–U N/A, hai Overall = Q. Nếu phản hồi ngoài phạm vi dùng thông báo TP.HCM dù hệ thống rộng hơn, ghi hạn chế; không tự đổi điểm đã có, cần hai bên duyệt.

## 3. Điểm cần chốt
- T6 (index 6, 28; 6 lượt dev): đề xuất giữ S áp dụng và yêu cầu đủ quan hệ làm bằng chứng cho số đếm, phù hợp rubric strict hiện hành; R vẫn đo số đếm độc lập. Nếu chọn S=N/A cho câu chỉ hỏi số đếm, phải cập nhật mẫu số và công thức cho tất cả phương pháp trước test; không đổi chỉ vì điểm.
- T1/T7: chấp nhận “thuộc” nếu ánh xạ một-một không mơ hồ, không có mâu thuẫn về toàn bộ/một phần. T2/T4/T5 cần thể hiện quan hệ một phần rõ hoặc suy ra không mơ hồ từ ngữ cảnh; nếu câu hỏi yêu cầu hình thức, phải thể hiện rõ. Index 27 Naive RAG là ca cần xác nhận chung; hai phiếu hiện chấm S=1.
- Synthetic: U=0 nếu chỉ có metadata nội bộ không truy xuất trực tiếp tới văn bản pháp lý. Không khẳng định mọi chunk synthetic đều sai nội dung. T và U là hai tiêu chí khác nhau.
- Nếu thay quy tắc thành phần, phải chấm lại các trường hợp bị ảnh hưởng trên toàn bộ dev trước khi khóa.

## 4. Giao thức E3 — quyết định còn mở
- Lượt dev đã lưu là province-assisted: 49/50 câu mỗi phương pháp có province_code từ nhãn; 1 câu ngoài phạm vi không có. Không ghi là question-only.
- `run_e3_test.py` hiện cũng tạo province_code từ trường province. Không được dùng script đó để tuyên bố test question-only.
- Đề xuất ưu tiên question-only nếu mục tiêu là chatbot nhận câu hỏi tự nhiên không cần chọn tỉnh; Vi đã yêu cầu dev question-only trước khi khóa. Dùng cùng giao thức trên cả ba phương pháp, xác nhận schema, chi phí, logging, backend và fingerprint. Chạy dev riêng trước khi chọn ứng viên/khóa, không xem gold test. Không dùng kết quả dev province-assisted thay cho dev question-only.
- Nếu sản phẩm thực sự yêu cầu người dùng chọn tỉnh trước, có thể chọn province-assisted làm giao thức chính sau phê duyệt chung và ghi rõ nguồn phạm vi; không mô tả là tự suy ra tỉnh. Hai chế độ báo riêng, không gộp.
- Main test và challenge báo riêng. E2 MRC gold-context không so trực tiếp với E3 end-to-end.

## 5. Kết quả dự thảo với điểm thành phần hiện có
| Phương pháp | Answer Strict | Legal Metadata Strict |
|---|---:|---:|
| Rule-based | 48/50 | 48/50 |
| Naive RAG | 47/50 | 1/50 |
| Modular RAG | 48/50 | 48/50 |

## 6. Phê duyệt
- Thư: chưa xác nhận.
- Vi: chưa xác nhận.
- Chỉ số chính: chưa chốt.
- Giao thức chính: chưa chốt.
- Phiên bản rubric cuối và ngày phê duyệt: chưa có.
- Không chạy test chính thức khi chưa hoàn tất phê duyệt, kiểm tra cấu hình, đầu vào và quyền thực nghiệm.

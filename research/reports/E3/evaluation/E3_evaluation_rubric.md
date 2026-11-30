# E3 — Rubric đánh giá v1.0

**Ngày 30/11/2026. Rubric chấm điểm đã được Vi xác nhận theo đề xuất Thư gửi; giao thức và cấu hình test chưa khóa.**

## 1. Nguồn và kiểm chứng chéo
- Phiếu Thư đã hiệu chỉnh có hỗ trợ AI: `E3_dev_review_Thu_checked.csv`, SHA-256 `30c274c62b29a59af5029971ee9f1d88d81c5a07c7d9043ade02638e22f80d97`.
- Phiếu Vi đã xác nhận có hỗ trợ AI: `E3_dev_review_Vi.csv`, SHA-256 `d763e4f3b1ce7439f1b94d87bf92cef04e160d16e228b5f633525016b3ad8708`.
- Blank: SHA-256 `f3c9cd189946c0f436c25e701df6c6920b623b44bc9c0594ded3d094c057059b`.
- 150 cặp (id, model) duy nhất, khớp A–P sau đổi CRLF thành LF trong bộ nhớ; không thay đổi file nguồn. Một ô answer ở index 11 Naive RAG khác dạng xuống dòng.
- Q: 150/150; R–U: mỗi tiêu chí 144/144, κ=1; V: 104/150, 69.33%, κ=0.16444660. Sáu N/A được loại khi tính R–U; không có trường hợp một bên bỏ trống. Đây là đồng thuận giữa hai bản đã hiệu chỉnh/xác nhận, không phải hai phiếu mù nguyên thủy.
- 46 bất đồng V đều ở Naive RAG, do công thức Q–T so với Q–U, không có bất đồng Q–U. Không sửa phiếu ban đầu.

## 2. Quy tắc thống nhất
| Tiêu chí | Quy tắc |
|---|---|
| Q Action | Đúng hành động answer/clarify/abstain. Câu cần trả lời nhưng no_answer: Q=0. |
| R Entity/count | Đúng thực thể đích/nguồn được hỏi hoặc số lượng; thiếu/thừa/sai thực thể được yêu cầu: 0. |
| S Relation | Đúng chiều, đủ quan hệ được yêu cầu; không đánh đồng một phần và toàn bộ. T3 yêu cầu bao phủ mọi nguồn trong câu hỏi, dù tên đích đúng. |
| T Source text | Đúng số hiệu và điều/khoản khi gold cung cấp; thiếu điều/khoản gold thì đối chiếu số hiệu, ghi rõ giới hạn. Không chấp nhận căn cứ sai đã xác minh. |
| U Source metadata | Metadata dẫn tới căn cứ pháp lý phù hợp, đủ các điều/khoản khi gold yêu cầu; internal://synthetic đơn thuần không đạt U dù text đúng. Nếu có liên kết nguồn pháp lý truy xuất được và phù hợp, đánh giá theo nội dung metadata, không theo tên pipeline. |
| V Overall | Báo hai chỉ số: Answer Strict = Q AND R AND S AND T; Legal Metadata Strict = Q AND R AND S AND T AND U. LMSA là chỉ số chính, ASA là chỉ số bổ trợ. |

Với gold answer, điểm bắt buộc là 0/1; lỗi hoặc thiếu phản hồi vẫn thuộc mẫu số. Với clarify/abstain, chỉ chấm Q; R–U N/A, hai Overall = Q. Phản hồi ngoài phạm vi chỉ nhắc TP.HCM dù hệ thống rộng hơn: ghi hạn chế; giữ điểm Action nếu từ chối phù hợp. Không đổi điểm đã thống nhất.

## 3. Quy tắc cho các trường hợp đặc biệt
- T6 (index 6, 28; 6 lượt dev): giữ S áp dụng và yêu cầu đủ quan hệ làm bằng chứng cho số đếm, phù hợp rubric strict hiện hành; R vẫn đo số đếm độc lập. Không đặt S=N/A cho câu đếm có gold answer.
- T1/T7: chấp nhận “thuộc” nếu ánh xạ một-một không mơ hồ, không có mâu thuẫn về toàn bộ/một phần. T2/T4/T5 cần thể hiện quan hệ một phần rõ hoặc suy ra không mơ hồ từ ngữ cảnh; nếu câu hỏi yêu cầu hình thức, phải thể hiện rõ. Index 27 Naive RAG: hai phiếu chấm S=1, giữ điểm theo diễn giải thống nhất.
- Synthetic: U=0 nếu chỉ có metadata nội bộ không truy xuất trực tiếp tới văn bản pháp lý. Không khẳng định mọi chunk synthetic đều sai nội dung. T và U là hai tiêu chí khác nhau.
- Nếu thay quy tắc thành phần, phải chấm lại các trường hợp bị ảnh hưởng trên toàn bộ dev trước khi khóa.

## 4. Giao thức và trạng thái khóa
- Vi đề xuất province-assisted làm giao thức chính, phù hợp giao diện chọn tỉnh. Thư cần xác nhận đề xuất này và kiểm tra không có cam kết question-only riêng với GVHD.
- Dev đã thực hiện theo province-assisted: 49/50 câu mỗi phương pháp nhận mã tỉnh từ nhãn; câu ngoài phạm vi không gửi mã. Cùng câu hỏi, kho tri thức và phạm vi được cấp cho cả ba phương pháp; chính sách retrieval/fallback nội bộ có thể khác nhau. Không tuyên bố tự suy ra tỉnh.
- Question-only nếu thực hiện phải là điều kiện riêng có dev riêng, không gộp số liệu. Main test và challenge báo riêng. Không so trực tiếp E2 gold-context với E3 end-to-end.
- Chưa chạy test đến khi khóa cấu hình, chọn demo trên dev, xác nhận fingerprint, quyền provider/logging và SHA-256 input.

## 5. Điểm dev thống nhất (province-assisted)
| Phương pháp | ASA | LMSA (chính) |
|---|---:|---:|
| Rule-based | 48/50 = 96% | 48/50 = 96% |
| Naive RAG | 47/50 = 94% | 1/50 = 2% |
| Modular RAG | 48/50 = 96% | 48/50 = 96% |

## 6. Truy vết
- `E3_dev_review_final.csv`: dùng A–P từ blank, Q–U đồng thuận; giữ hai Overall gốc và tính ASA/LMSA riêng; hai cột notes giữ nguyên. Không thay thế phiếu nguồn, không thay đổi agreement gốc.
- Đề xuất chọn Rule-based cho demo trên dev (LMSA và ASA ngang Modular; latency và độ phức tạp thấp hơn), chờ nhóm xác nhận trước test.
- Phê duyệt rubric: Vi xác nhận trong phản hồi do Thư cung cấp ngày 30/11/2026, đồng ý đề xuất Thư. Không có chữ ký tự động. Phê duyệt giao thức, demo, cấu hình, quyền provider và logging: chưa xác nhận đầy đủ.

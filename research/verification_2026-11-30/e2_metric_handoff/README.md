# E2 — Bàn giao context-only và metric đã kiểm chứng

Nguồn là `research/verification_2026-11-30/audit_saved.py` tại commit `1b5121cb7dce19c410bb0ef0825fc78dd3663236`, đọc bằng `git show`. Bốn định nghĩa hàm được chép nguyên văn và `verify_dev.py` kiểm lại từng định nghĩa so với Git.

| Thành phần | Dòng nguồn | Tệp bàn giao |
|---|---|---|
| `nfc`, helper dùng chung | 16–17 | `context_only.py` |
| `context_reader`, dự đoán chỉ từ context | 117–123 | `context_only.py` |
| `norm`, chuẩn hóa câu trả lời | 20–24 | `e2_metrics.py` |
| `scores`, Strict và Normalized EM/token F1 | 27–37 | `e2_metrics.py` |
| Trung bình và kiểm prediction đã lưu | 56–70 | `verify_dev.py` kiểm cả giá trị đầy đủ và kết quả lịch sử làm tròn 6 chữ số |

Các hàm chỉ dùng thư viện chuẩn Python `re`, `unicodedata`, `collections.Counter`. Module metric dùng lại `nfc` từ module context-only. Module dự đoán không nhập module chấm điểm, không nhận câu hỏi, gold hoặc đường dẫn. Mã chấm gọi riêng sau khi đã có prediction.

## Cách dùng

Chạy Python từ thư mục này hoặc thêm thư mục này vào đường dẫn import.

```python
from context_only import context_reader
from e2_metrics import scores

prediction = context_reader("Đơn vị mới có tên gọi là xã Minh An.")
# Bước chấm riêng, sau suy luận.
golds = ["xã Minh An"]
strict_em, strict_f1 = scores(prediction, golds)
normalized_em, normalized_f1 = scores(prediction, golds, True)
```

## Hành vi giữ nguyên

- Context-only chuẩn hóa toàn bộ context sang NFC. Dùng marker “có tên gọi là” ở dạng NFC, regex không phân biệt hoa/thường và cho phép `\s+` giữa các từ của marker và trước cụm tên. `re.search` chọn lần khớp hợp lệ đầu tiên. Nhóm capture dừng trước dấu chấm ASCII, chấm phẩy ASCII hoặc LF. Kết quả được `strip()`. Không có match thì trả chuỗi rỗng. Đây là toàn bộ xử lý dấu câu của reader.
- Cả hai metric chuẩn hóa NFC rồi dùng `.lower()`, giữ dấu tiếng Việt, dùng `.split()` và nối lại bằng một khoảng trắng. Không dùng `.casefold()`.
- Strict giữ dấu câu. Dấu chấm cuối có thể làm sai EM và đổi token cuối. Normalized thay mỗi ký tự có Unicode category bắt đầu bằng `P` bằng một khoảng trắng trước khi gộp whitespace. Ký hiệu ngoài nhóm đó, chẳng hạn `+`, vẫn giữ.
- EM là so bằng chuỗi đã chuẩn hóa. Token F1 dùng token phân tách bằng whitespace và giao đa tập `Counter`, với công thức `2 * số token chung / tổng số token`. Cả hai chuỗi chuẩn hóa rỗng cho EM=1, F1=1. Chỉ một chuỗi rỗng cho EM=0, F1=0.
- Với nhiều gold, lấy max EM và max F1 riêng trên các gold. Với danh sách gold rỗng, hàm gốc trả tuple rỗng. Dataset kiểm chứng có gold hợp lệ.
- `scores` trả điểm theo mẫu trên thang 0–1. `verify_dev.py` báo trung bình trên thang phần trăm.

## Kiểm chứng và đối chiếu Notebook 05

Từ gốc worktree, chạy:

```powershell
python -B research/verification_2026-11-30/e2_metric_handoff/verify_dev.py
```

Script chạy các fixture tự chứa, kiểm 126 train và 37 dev trong ZIP VNAB v1.0, chấm lại 74 prediction E2 dev đã lưu. Đối chiếu EM/F1 từng mẫu với CSV gốc; Strict tổng hợp khớp JSON gốc ở dung sai tuyệt đối `1e-12`. Các giá trị chưa làm tròn được lưu trong `verification_results.json` và khớp báo cáo lịch sử sau làm tròn sáu chữ số.

Các hàm Strict của Notebook 05 và `research/scripts/grade_e2_test.py` được tách bằng AST, không chạy cell suy luận hay CLI test. Hai hàm có cùng NFC/lower/whitespace và giữ dấu câu. Nhánh F1 khi một hoặc hai chuỗi rỗng được viết khác nhưng cho cùng kết quả. Đã so theo từng gold trên cả 74 prediction và fixture. Notebook/scorer hiện lấy max EM và max F1 riêng cho danh sách gold hợp lệ; lớp evaluator của script từ chối danh sách gold rỗng. Notebook 05 và grader chưa tích hợp Normalized hay context-only. Gói này cung cấp đúng hai phần đã dùng trên dev, không đổi lựa chọn metric chính.

`checksums.sha256` bao gồm năm tệp dữ liệu và mã bàn giao, ngoại trừ chính manifest. Không cần model, checkpoint, API hay dữ liệu test VNAB.

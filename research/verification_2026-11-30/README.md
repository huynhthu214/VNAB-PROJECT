# Kiểm chứng thực nghiệm và phiếu E3 dev của Vi

- [Phiếu chính thức](E3_dev_review_Vi.csv) và [bản lưu lịch sử](E3_dev_review_Vi_suggested.csv) là phiếu cá nhân có hỗ trợ AI, do Vi kiểm chứng và xác nhận ngày 30/11/2026. Chờ hai thành viên hoàn thành phiếu và thống nhất rubric trước khi tính đồng thuận.
- [Báo cáo nghiệm thu E3](e3_review_report.md) có bảng điểm, phân tích Notes và biểu đồ. Kết quả thuộc lần chạy **có cấp tỉnh từ nhãn**. Dùng các cột theo tiêu chí khi trích điểm Overall.
- [Kiểm chứng E1/E2/E3](verification_report.md) và [kết quả tái tính](audit_results.json) phân biệt test ViBidLQA đã lưu với dev VNAB. Lệnh E3 test trong báo cáo tham chiếu công cụ nghiên cứu Vi đang giữ cục bộ, chưa thuộc bản phát hành này. Cần khóa rubric, cấu hình và quyền chạy trước khi thực nghiệm trên test.

Từ gốc repository, chạy kiểm chứng lại trong thư mục đầu ra mới. Bước tạo biểu đồ cần Matplotlib. Phiếu chính thức xuất ra trong thư mục kiểm chứng lại để bảo toàn các bản đã phát hành.

```powershell
$p = 'research/verification_2026-11-30'
$out = New-Item -ItemType Directory '<thư_mục_đầu_ra_mới>'
python -B "$p/audit_saved.py" --worktree . --out $out.FullName
python -B "$p/summarize_vi_review.py" --blank research/reports/E3/evaluation/E3_dev_review_blank.csv --suggested "$p/E3_dev_review_Vi_suggested.csv" --official "$($out.FullName)/review.csv" --out "$($out.FullName)/e3_review"
```

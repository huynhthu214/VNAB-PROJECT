# Biểu đồ thực nghiệm cho báo cáo

Mở [05_final_report_figures.ipynb](../../notebooks/05_final_report_figures.ipynb) bằng VS Code hoặc Jupyter. Notebook đã thực thi và giữ bảng, đường dẫn nguồn, kết quả đối chiếu cùng ảnh trong output. Dùng tìm kiếm theo tiêu đề cell. Chạy lại tuần tự với pandas, Matplotlib và IPython nếu cần tái tạo trong bố cục workspace hiện tại. Nguồn tổng hợp được phép chia sẻ nằm trong sources/, cùng checksum và source_provenance.json. Notebook cũng đọc ZIP VNAB train/dev đã có trong Git. Các bảng chiếu chỉ giữ best_epoch hoặc số đếm QA theo split. Chạy toàn bộ từ gốc repo hoặc thư mục con của repo. Chạy lại các cell ghi ảnh và manifest vào thư mục hiện tại.

| Cell | Hình | Nguồn chính |
|---|---|---|
| 3.3 | hinh_3_3_training_loss | training_log.csv E1 FULL official |
| 3.4 | hinh_3_4_validation_f1 | dev_history.json và selection_manifest.json E1 FULL |
| 3.5 | hinh_3_5_e1_comparison | dev_comparison.csv và test_comparison.csv E1 FULL |
| 4.4 | hinh_4_4_question_distribution | dataset_type_statistics.csv, thống kê VNAB v1.0 và test khóa |
| 4.6 | hinh_4_6_e2_formal | overall.csv trong ZIP E2 formal |
| 4.7 | hinh_4_7_e3_dev | E3_dev_by_method.csv sau thống nhất rubric |
| 4.8 | hinh_4_8_e3_formal | scores.csv trong ZIP E3 formal V4 |
| 4.9 | hinh_4_9_e3_criteria | criteria.csv trong ZIP E3 formal V4 |

Dùng Change Picture trong Word và giữ caption của Word. Chọn PNG 300 DPI hoặc SVG để giữ dạng vector. Metadata PNG quy đổi từ pixel/mét nên trình đọc có thể hiển thị 299,9994 DPI. figures_manifest.csv ghi checksum nguồn và từng ảnh. Biểu đồ E3 dev được vẽ lại từ bảng gốc vì PNG cũ có 200 DPI.

Hình 3.3 giữ hai loss hợp lệ của lượt bỏ cập nhật và chỉ vẽ trung bình trượt sau khi có đủ 25 bản ghi. Hình 3.4 dùng trục thu hẹp có nhãn. Hình 4.8 báo main và challenge riêng. Hình 4.9 gộp hai split để phân tích tỷ lệ đạt Q–U sau consensus.

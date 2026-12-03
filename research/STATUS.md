# Trạng thái nhánh dữ liệu

26/11/2026, giờ Việt Nam. Mục tiêu gửi gói train/dev cho Thư **trước 10:30 ngày 27/11**, hạn bàn giao **trước 11:30 ngày 27/11**. Vi bận từ 18:00 thứ Sáu và nghỉ hoàn toàn thứ Bảy 28/11.

## Kế hoạch theo deadline mới

| Mốc giờ Việt Nam | Việc và điều kiện |
|---|---|
| Tối 26/11 | Task 04 → 06 → 05. Chốt đối chiếu ở mức đủ để sàng lọc lịch sử, tạo proposal riêng, schema và pilot ứng viên. Vi duyệt schema, danh sách nhóm và CSV pilot trước khi cho phép Task 07–09. |
| Tối 26/11 sau khi được duyệt | Ưu tiên xử lý mẫu được duyệt và chuẩn bị phần kỹ thuật sinh, kiểm và chia dữ liệu. Khóa nhóm test trước sinh biến thể. Giữ các mẫu chờ rà riêng. |
| 27/11 trước 09:30 | Chốt train/dev theo nhóm, kiểm overlap với reservation đã duyệt, xuất MRC, chạy validation. Dựa trên số mẫu được duyệt thực tế để quyết định bản đầy đủ hay pilot. |
| 27/11 trước 10:30 | Đóng gói Task 10. Gửi QA/MRC train/dev hoặc pilot đã duyệt, kèm schema, README, manifest train/dev, thống kê, validation và checksum. |
| 27/11 trước 11:30 | Xác nhận Thư nhận file, đọc được JSONL, thử tokenize và một batch nếu môi trường cho phép. Chuyển ghi chú tái lập và blocker để Thư tự làm tiếp thứ Bảy. |

## Kết quả hiện tại

- Task 01–03 hoàn tất. Snapshot v1.0 đã kiểm lại hash và số dòng, gồm 2.487 dòng cấp xã, 19 dòng cấp tỉnh và 9 văn bản. Xem [audit nguồn](reports/source_audit.md) và [manifest](data/raw/source_manifest.json).
- Task 04 hoàn tất phần nhập và đối chiếu hiện vật. Hai bản có 588 dòng mỗi bản. Chưa xác định đầy đủ bộ input của mọi lượt lịch sử. Giữ hai bản và pilot cũ riêng.
- Task 06 hoàn tất đồ thị và đề xuất. 762 nhóm trên 2.484 quan hệ, cách ly 3 dòng. Có 64 nhóm qua bộ lọc sơ bộ, đề xuất 40 nhóm được lưu ngoài repo với trạng thái `proposed`. Vi giữ và duyệt danh sách riêng.
- Task 05 hoàn tất schema và pilot ứng viên. 18 Full QA đều `pending`, 14 MRC có span trong TXT. CSV review dùng UTF-8 BOM. Chưa có xác nhận của Vi hoặc smoke test tokenizer của Thư.
- Dừng trước Task 07. Xem [kết quả và lệnh tái lập](reports/task_04_06_audit.md).

## Chuẩn bị Task 07–09

- Pilot ứng viên v1.1 có 21 QA và 17 MRC. Giữ nguyên 15 QA và toàn bộ 14 MRC cũ. Ba QA bổ sung căn cứ được đưa về pending với hash mới; ba MRC Cà Mau mới cũng pending. Không import đề xuất duyệt AI. [CSV rà soát v1.1](data/pilot/v1.1/pilot_review.csv)
- Giữ 40 nhóm test chính và đề xuất 12 nhóm challenge, trong đó 10 có tín hiệu lịch sử. Danh sách kết hợp chỉ có trong file riêng ngoài repo. Kiểm overlap pilot v1.1 trên cả hai phần đã PASS. Chờ Vi chốt danh sách và độ phủ nhóm khó.
- Đã kiểm fixture cho lỗi Unicode, sinh QA, bảo toàn mã trong metadata, import review theo hash, loại nhóm test, chia theo bằng chứng và đóng gói. CLI từ chối sinh dữ liệu thật khi reservation còn proposed. Hạn gửi gói trước 10:30 và hoàn tất bàn giao trước 11:30 ngày 27/11 giữ nguyên. [Lệnh và kiểm thử](reports/prepare_task_07_09.md)

## Task 07–09 chạy trên nguồn thật

- Đã import review v1 do Vi xác nhận, có hỗ trợ AI. 15 QA verified, 3 pending. Xuất 15 QA và 14 MRC để Thư thử pipeline. [MRC pilot đã duyệt](data/pilot/approved_v1/mrc_sample.jsonl) · [Checksum](data/pilot/approved_v1/checksums.sha256)
- Khóa 40 nhóm chính và 12 challenge trong thư mục riêng ngoài repo. Fingerprint, ID và kiểm overlap trên hai pilot đều PASS.
- Đã sinh 240 QA pending và 156 MRC hợp lệ từ 176 nhóm, phủ tám tỉnh. Kiểm chia thử đạt train 190 QA/125 MRC, dev 50 QA/31 MRC. Dữ liệu này vẫn là ứng viên, chưa xuất split chính thức.
- Vi rà [100 dòng ưu tiên đầu](data/candidates/v1/dataset_review.csv) và [sáu mẫu pilot còn pending](data/pilot/v1.1/pilot_review_pending_six.csv). Dừng trước import review hàng loạt. [Kết quả chạy và lệnh bàn giao](reports/task_07_09_run.md)

## MRC bàn giao cho Thư

- Schema MRC v1.1 giữ bản ghi phẳng SQuAD và thêm tám trường metadata từ Full QA. Giữ schema v1 cũ và mọi JSONL/CSV đã duyệt hoặc đang review. Kiểm hồi quy PASS cho 14 MRC đã duyệt, 17 MRC pilot v1.1 và 156 MRC ứng viên. Gói train/dev từ CLI package sử dụng schema mới.
- [Sáu ứng viên bổ sung](data/pilot/metadata_v1.1/pilot_additional_review.csv) gồm ba câu Cà Mau pilot v1.1 và ba P0 từ batch. Cả sáu vẫn pending. Chia thử 20 khối kết quả 16 train/4 dev. Gói pilot chỉ ghi sau khi sáu mẫu được Vi duyệt. [Lệnh xuất](reports/mrc_handoff_v1.1.md)
- Mục tiêu gửi pilot cho Thư tối nay và hoàn thiện kiểm chứng, chuẩn bị dataset chính thức trước 09:30 sáng 27/11. Thư tự tải checkpoint và chạy tokenizer/huấn luyện.

## Task 07–10 hoàn tất

- [Pilot v1.1](handoff/pilot-v1.1/vnab-pilot-v1.1.zip) đã xuất 20 QA/MRC verified, split 16/4, có metadata. Sáu mẫu bổ sung được đối chiếu ID đầy đủ và hash với hai CSV do Vi xác nhận.
- [Dataset thực nghiệm v1.0](handoff/v1.0/vnab-dataset-v1.0.zip) đã xuất 249 QA và 163 MRC verified. Train có 199 QA/126 MRC, dev có 50 QA/37 MRC. Cả 20 vị trí split của pilot được giữ nguyên.
- Batch đã import 228 approve, 2 revise, 10 reject. Cách ly năm mapping gán sai nhãn theo khoản 164. 10 reject trùng mapping, đáp án và bằng chứng với pilot đã duyệt. Kiểm chứng có hỗ trợ AI, do Vi xem xét và xác nhận.
- PASS cho schema, metadata, provenance, span, leakage, manifest, checksum và ZIP. NOT RUN cho tokenize/batch và huấn luyện. [Nhật ký release](reports/experimental_release_v1.md) · [SHA-256 hai ZIP](reports/handoff_archives.sha256)

## Task 11 — chờ Vi duyệt ứng viên test

- Đã xuất riêng 76 Full QA / 29 MRC test chính và 24 Full QA challenge, toàn bộ pending. Manifest và review nằm ngoài repository. Giữ nguyên reservation, snapshot và hai gói đã đóng băng. [Thống kê và leakage tổng hợp](reports/task11_leakage_summary.md)
- Công cụ chấm MRC/E3, xuất request dev, breakdown, bảng so và biểu đồ đã kiểm fixture. Smoke offline 50 QA dev đã chạy, không gọi production, DB, embedding hoặc provider. E1/E2, E3 backend và chạy chính thức trên test là NOT RUN. [Hướng dẫn E3 và checklist checkpoint](reports/task11_e3_dev_guide.md)
- Dừng để Vi kiểm nội dung test. Vi bận từ 18:00 thứ Sáu 27/11, nghỉ thứ Bảy 28/11. Mục tiêu khóa và hoàn thiện phần kỹ thuật/thực nghiệm trước tối Chủ nhật 29/11 nếu nhãn, checkpoint và môi trường sẵn sàng.

### Sau khi Vi xác nhận review có hỗ trợ AI

- Đã import 64 approve và giữ 36 pending. Tất cả 29 MRC test chính đã qua review và giữ nguyên câu hỏi, context, đáp án, span.
- 33 mẫu được bổ sung căn cứ, có hash mới, chờ xác nhận. Ba mẫu main có đoạn trích khớp tọa độ nhưng thiếu bằng chứng cho một thực thể nguồn, giữ hash cũ và ghi blocker trong thư mục riêng.
- Đã kiểm lại schema, span, nguồn, tính đủ mapping, overlap và checksum trên 100 câu. PASS phần kỹ thuật và cách ly. FAIL riêng kiểm độ phủ căn cứ của ba mẫu. 110 lượt lịch sử chưa nhận diện được nhóm. Chưa khóa, chưa chuyển file cho Thư và chưa chạy test. [Thiết kế và quy trình khóa](reports/task11_final_evaluation_plan.md)

### Rà lại ba blocker pháp lý

- Đã xác nhận đầy đủ căn cứ cho ba mẫu sau khi đối chiếu nguyên văn TXT, bản công bố chính thức, workbook và mã trước sắp xếp. Lỗi nhận diện trước đó do từ bị dính ở ranh giới nguồn và đích. Ba mẫu chỉ đổi metadata và hash, vẫn pending. Báo cáo cấp mẫu và trích đoạn giữ ngoài repo.
- Đối chiếu lại 100 câu, 29 span MRC và leakage với train/dev và giữa hai pool đạt. 64 verified và 33 mẫu pending trước đó giữ nguyên. Hiện cả 36 hash pending chờ Vi xác nhận. Chưa khóa tập hoặc chạy mô hình.

### Test v1.0 đã khóa

- Đã import 36 quyết định cuối sau check-only. Khóa lúc 23:40:47 ngày 26/11/2026, UTC+7. Có 76 QA chính, 29 MRC chính thuộc 23 nhóm và 24 QA challenge, tất cả verified.
- Kiểm định và checksum PASS, gồm 100 ID/hash, schema, 29 span, provenance, cách ly, hai ZIP phát hành và input-only đúng trường. Gold, manifest và toàn bộ dữ liệu test giữ ngoài repo. 110 lượt lịch sử chưa nhận diện nhóm; challenge có tín hiệu lịch sử.
- Kết thúc xây dựng dữ liệu. Chưa chuyển test cho Thư, chưa chạy checkpoint, backend hoặc E3 trên test. [Tổng kết khóa và điều kiện chạy Chủ nhật](reports/task11_test_freeze_summary.md)

### E3 preflight 27/11

- PostgreSQL 16.14 và pgvector 0.8.6 hoạt động. READ ONLY xác nhận 3.263 chunk có embedding và ghi ba hash snapshot. Backend 3000 và embedding 8001 chưa phản hồi; chưa xác thực provider.
- Chạy lại smoke 50 dev, phân tích cả 9 kết quả chưa phân giải hoặc hỗ trợ. Đã kiểm fixture capture HTTP và chuẩn bị cấu hình nháp. Chờ Vi duyệt môi trường cách ly, quyền ghi qa_logs và quyền provider trước khi gọi POST. Không đọc input test để chạy suy luận. [Preflight, lệnh dev và Chủ nhật](reports/e3_preflight_2026-11-27.md)

### E3 dev thực tế 27/11

- Đã tạo clone loopback, khớp ba fingerprint, bật Node M1 trên loopback và tắt prompt debug/outbound. Smoke 9 và batch 50 đạt, có 59 log trong clone, 0 provider inference. Log DB gốc không đổi trong phép đo trước/sau batch đầy đủ. CSV review M1 ở vùng ignore, accuracy chưa chốt.
- Vi duyệt Cohere miễn phí cho dev nếu còn quota. Chưa xác nhận tier/quota của key, cache model trống và RAM lúc preflight còn 2,2 GiB. M2/M4/M3 và khóa chung còn chờ. [Nhật ký chạy thật, dự trù và blocker](reports/e3_dev_execution_2026-11-27.md)
- Không chạy test, không thay đổi dataset, embedding gốc hoặc reservation.

### Gỡ phụ thuộc embedding M2/M4

- Đã kiểm tra đường đi của hai pipeline. M2 và nhánh hybrid M4 gửi nguyên câu hỏi tới encoder, cả hai không dùng reranker. M4 có thể trả lời trực tiếp qua SQL.
- Tìm thấy snapshot BGE-M3 đầy đủ trong cache. Chưa xác nhận revision lịch sử của vector trong kho. Đã chuẩn bị notebook Colab chỉ nhận 50 câu dev input-only, adapter loopback và giới hạn Cohere chung. Colab và batch M2/M4 chưa chạy. Cần artifact đã kiểm định và xác nhận quota miễn phí từ Dashboard. [Hướng dẫn và cấu hình dev](reports/e3_embedding_unblock_2026-11-27.md)

### Nghiệm thu phiếu E3 dev của Vi — 30/11/2026

- **PASS** 150 dòng, 50 câu mỗi phương pháp. A–P khớp blank, Q–V và logic Overall hợp lệ. Phiếu có hỗ trợ AI, do Vi kiểm chứng và xác nhận. Overall theo phiếu Vi là Rule-based 48/50, Naive RAG 1/50, Modular RAG 48/50.
- **FAIL** điều kiện question-only của lần chạy đã lưu, vì 49/50 câu mỗi phương pháp có cấp tỉnh từ nhãn. **NOT RUN** đối chiếu phiếu Thư, API, training và test VNAB. Chưa khóa cấu hình E3, còn chờ thống nhất rubric nguồn synthetic và Relation. [Báo cáo, bảng và biểu đồ](verification_2026-11-30/e3_review_report.md)

### Hoàn tất nghiệm thu nghiên cứu và bàn giao nội bộ · 03/12/2026

- E1, E2 và E3 formal V4 đã hoàn tất nghiệm thu và đóng băng. Báo cáo main và challenge riêng. Kết quả tổng hợp và các nguồn được phép dùng để tái tạo tám hình trong research/artifacts/final_report_figures/.
- Demo: lint/build, health, danh mục và Rule-based đã kiểm qua API. Kiểm tra giao diện thủ công và RAG live chưa nghiệm thu. Tham khảo research/reports/task12/.
- Data.zip có dump demo đã kiểm phục hồi. Gói chuyển qua kênh nội bộ khi phạm vi dữ liệu nguồn được xác nhận. Dump là kho ứng dụng. Snapshot nghiên cứu E3 V4 được quản lý riêng.
- Notebook 05 lưu output và dùng đường dẫn tương đối trong repository. Checkpoint fine-tuned E1/E2 chưa tìm thấy trong phạm vi kiểm kê local.

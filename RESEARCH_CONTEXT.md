# Bối cảnh nghiên cứu — địa giới hành chính

## Nguồn và mức độ chắc chắn
Nguồn nội bộ đã đọc: `bao_cao_v4.docx` (đặc biệt mục 4.1–4.5), `Ke_hoach.docx` (26/11–02/12), `schema.sql`, `migration_add_chunk_province.sql`, `Cấu trúc đồ án - Luận văn hướng nghiên cứu.txt`. Các file này không thay thế repository hoặc DB đang chạy. Kế hoạch mới điều chỉnh mốc bàn giao vì Vi OFF 28/11; các mục tiêu số lượng và giờ là đề xuất, không phải yêu cầu cứng GVHD. Chưa xác nhận GPU, dữ liệu thực tế, quyền DB, đường dẫn repo, giấy phép hoặc kết quả mới. Nếu nguồn mâu thuẫn, ghi rõ và hỏi nhóm; không tự sửa báo cáo lịch sử.

## Hiện trạng (báo cáo v4)
Đề tài: Xây dựng hệ thống hỏi đáp tự động về địa giới hành chính khu vực miền Nam Việt Nam sau sáp nhập. Phạm vi 8 tỉnh/thành mới: TP.HCM, Đồng Nai, Tây Ninh, Cần Thơ, Vĩnh Long, Đồng Tháp, An Giang, Cà Mau; 854 đơn vị mới theo báo cáo. Nguồn là nghị quyết 202/2025/QH15 và nghị quyết sắp xếp cấp xã từng tỉnh, Excel mapping, văn bản pháp lý. TP.HCM có 493 dòng mapping (395 toàn bộ, 98 một phần), không suy ra tổng 8 tỉnh từ số chunk. Kho 3263 chunk tại lượt chạy chính thức, có chunk tổng hợp; snapshot hiện tại có thể khác.

Kiến trúc báo cáo: React/Vite, Node/Express, Python/FastAPI, PostgreSQL/pgvector/pg_trgm, Docker Compose; BGE-M3 embedding, BGE-reranker-v2-m3, Gemini/Cohere. Xác minh tên và đường dẫn trong repo.

| Phương pháp | Cơ chế | Accuracy checker cũ Gemini/Cohere |
|---|---|---|
| M1 Rule-based | SQL tra cứu | 95,7% / 95,7% |
| M2 Naive RAG | vector cosine top 5 + LLM | 86,9% / 81,6% |
| M3 Advanced RAG | rewriting, rerank, top 12 | 85,0% / 76,2% |
| M4 Modular RAG | router SQL hoặc hybrid vector/keyword RRF | 98,8% / 99,0% |

Đây là bốn kiến trúc, không phải bốn mô hình tự huấn luyện. M4 route 521/588 structured, 67 hybrid; ước lượng chấm tay có trọng số 97,4%/98,0%. Checker chuỗi bỏ sót hai lỗi mơ hồ Cần Thơ; 36 pilot nằm trong test; train=0; 588 câu sinh từ nguồn mapping, chưa có test tự nhiên độc lập. 4704 dòng là 588 × 4 × 2. Không dùng kết quả cũ làm kết quả mới. NORMALIZE_VN cải thiện M1 T7 0/24 lên 23/24; M3_SAFE_REWRITE cải thiện T1 Cohere 61/83 lên 79/83; cả hai là hậu kiểm trên test cũ, không phải kết quả độc lập. M4 không mặc nhiên là phương pháp tốt nhất trên test mới.

## Nhóm câu hỏi lịch sử
T1 một cũ → một mới; T2 một cũ bị chia → nhiều mới; T3 nhiều cũ → một mới; T4 sáp nhập một phần; T5 mới → cũ; T6 đếm; T7 viết sai/không dấu; T8_ambiguous mơ hồ; T8_out_of_scope ngoài phạm vi. T3/T5 có thể trùng sự kiện nhưng khác ý định, cần cùng nhóm. 161 câu TP.HCM, 61 mỗi tỉnh còn lại; `generateTestMatrix.js`, `test_matrix_TPHCM.xlsx` và các file tương ứng cần tìm thật. Không tự gán tên cột hoặc vị trí file.

## Định hướng mới
Đóng góp chính là dataset QA tiếng Việt chuyên ngành có nguồn, nhãn, context và test độc lập; nghiên cứu phương pháp có sẵn, không tuyên bố thuật toán mới. Website minh họa phương pháp chọn trên dev. Tên đề xuất (chưa duyệt): Xây dựng bộ dữ liệu và thực nghiệm các phương pháp hỏi đáp tự động tiếng Việt về địa giới hành chính khu vực miền Nam Việt Nam sau sáp nhập.
- RQ1: phương pháp QA trên dataset công bố hoạt động thế nào?
- RQ2: fine-tuning có cải thiện MRC địa giới không?
- RQ3: các kiến trúc end-to-end khác nhau thế nào về độ đúng, nguồn, độ trễ?
- RQ4: dạng câu hỏi nào khó và vì sao?

E1 MRC có context trên ViBidLQA_v1, giữ split công bố, ít nhất hai cấu hình tương thích, EM/F1. E2 MRC địa giới trên subset span, cùng context/split, trước/sau fine-tune nếu khả thi. E3 end-to-end: Rule-based có chuẩn hóa tiếng Việt, Naive RAG, Modular RAG; Advanced RAG và retriever+reader nếu kịp. Đo thực thể, quan hệ, hành động, nguồn, latency; retrieval Recall@k/MRR nếu có gold evidence. Không so trực tiếp EM/F1 gold context với accuracy end-to-end. Chọn trên dev, khóa config/seed/checkpoint trước test. Lưu dự đoán gốc, lỗi, phần cứng và phiên bản. Nếu hết ngày 27/11 không train được, giảm batch/mẫu/model, thử checkpoint có sẵn; nếu vẫn không được, inference ít nhất hai phương pháp phù hợp, báo GVHD và ghi chưa train.

Nguồn ngoài theo kế hoạch (chưa kiểm lại trong lần tạo tài liệu): https://huggingface.co/datasets/ntphuc149/ViBidLQA_v1 ; https://github.com/ntphuc149/ViLQA ; tham khảo UIT-ViQuAD, HUFI-PostGrad. Thư kiểm giấy phép, split, schema, khả năng chạy.

## Phân công và báo cáo
Vi: kiểm kê, QA, nhãn, split, dữ liệu, demo. Thư: khảo sát phương pháp, E1/E2/E3, môi trường, metric/log. Cả hai chốt schema, chấm độc lập test, phân tích lỗi. Chương 1 bối cảnh/gap/mục tiêu; 2 công trình và nền tảng; 3 dataset công bố/phương pháp/thực nghiệm sơ bộ; 4 dataset mới và thực nghiệm; 5 demo; 6 kết luận. Hướng dẫn cấu trúc chung đề xuất 10–20 công trình gần đây, chương 1 khoảng 8–10 trang, chương 3 khoảng 5–10 trang, kết luận 2–5 trang; đối chiếu yêu cầu GVHD trước khi áp dụng. Không bịa tài liệu tham khảo.

## Schema DB tham chiếu
9 bảng: legal_documents, provinces_old/new, province_mapping, admin_units_old/new, unit_mapping, document_chunks, qa_logs. Join unit_mapping.old_unit_id → admin_units_old.id; new_unit_id → admin_units_new.id → provinces_new.id qua province_new_id; decision_document_id → legal_documents.id. old có parent_name, province_old (text), province_old_id (FK có thể null), unit_type; new có name, code, unit_type. merge_type chỉ toan_bo/mot_phan. province_mapping nối old_province_id/new_province_id. Các cột article_no/clause_no/point_no được ALTER cuối schema, cần introspection. document_chunks có content, document_id, section_label, embedding_model, content_tsv, embedding (1024 sau migration), province_new_id từ migration riêng. Không chạy migration để kiểm kê. Không mặc định mọi cột đã tồn tại; kiểm tra null, FK và tài liệu nguồn. Không xuất qa_logs có dữ liệu người dùng.

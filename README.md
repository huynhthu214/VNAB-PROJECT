# Hệ thống hỏi đáp tự động về địa giới hành chính mới ở khu vực miền Nam Việt Nam

## 1. Giới thiệu

Dự án Công nghệ thông tin hướng nghiên cứu về hỏi đáp tiếng Việt đối với các đơn vị hành chính cấp xã trước và sau đợt sắp xếp năm 2025. Dự án tập trung xây dựng bộ dữ liệu chuyên biệt, thực nghiệm và so sánh các phương pháp hỏi đáp; ứng dụng web là sản phẩm minh họa kết quả nghiên cứu.

Phạm vi gồm 8 tỉnh, thành phố: TP. Hồ Chí Minh, Cần Thơ, An Giang, Cà Mau, Đồng Nai, Đồng Tháp, Tây Ninh và Vĩnh Long.

## 2. Nhóm thực hiện — Done Team

| Thành viên | MSSV | Phụ trách chính |
| --- | --- | --- |
| Huỳnh Minh Thư | 52300068 | Backend, phương pháp hỏi đáp và thực nghiệm |
| Phan Thúy Vi | 52300084 | Frontend, xây dựng và kiểm định bộ dữ liệu, demo |

## 3. Nội dung nghiên cứu và chức năng

- Khai thác ViBidLQA (3.013 mẫu) để thực nghiệm mô hình XLM-RoBERTa trước và sau tinh chỉnh (E1).
- Xây dựng VNAB từ 8 tệp Excel và 9 văn bản nghị quyết: 2.487 dòng ánh xạ nguồn, 2.484 cạnh đồ thị, 762 nhóm quan hệ; 349 mẫu Full QA, trong đó có 192 mẫu MRC.
- Đánh giá đọc hiểu máy trên VNAB bằng Zero-shot, Fine-tuned và Context-only (E2).
- So sánh hỏi đáp đầu cuối bằng Rule-based, Naive RAG và Modular RAG (E3), sử dụng ASA, LMSA và độ trễ phản hồi.
- Ứng dụng web hỗ trợ chọn địa phương, hỏi đáp, tra cứu đơn vị hành chính trước/sau sắp xếp và xem căn cứ pháp lý khi có.

Rule-based được chọn làm phương pháp mặc định của ứng dụng minh họa dựa trên tập phát triển (ASA và LMSA đều đạt 96%, ngang Modular RAG), không phụ thuộc LLM khi trả lời. Đây không phải khẳng định phương pháp tốt nhất trong mọi tình huống. Mô hình XLM-RoBERTa của E2 được thực nghiệm riêng trong notebook, không tích hợp vào luồng hỏi đáp web.

## 4. Công nghệ sử dụng

| Thành phần | Công nghệ |
| --- | --- |
| Frontend | React, Vite |
| Backend | Node.js, Express |
| Cơ sở dữ liệu | PostgreSQL 16, pgvector |
| Dịch vụ AI cục bộ | Python, FastAPI, Uvicorn, BGE-M3; BGE-reranker-v2-m3 cho cấu hình có reranking |
| LLM | Gemini, Cohere (tùy phương pháp và cấu hình) |
| Thực nghiệm MRC | Python, Jupyter/Google Colab, PyTorch, Transformers, XLM-RoBERTa |
| Môi trường triển khai | Docker, Docker Compose |

## 5. Cấu trúc thư mục

```text
vnab-project/
├── backend/              # API, xử lý hỏi đáp và truy xuất dữ liệu
├── database/             # Tài nguyên khởi tạo cơ sở dữ liệu
├── docs/                 # Tài liệu kỹ thuật và thiết kế
├── embedding_service/    # Dịch vụ embedding/rerank
├── frontend/             # Giao diện web
├── research/             # Notebook, script, dữ liệu và kết quả được phép bàn giao
├── docker-compose.yml    # Cấu hình Docker Compose
├── package.json          # Cấu hình gói tại thư mục gốc
├── package-lock.json     # Khóa phiên bản phụ thuộc
└── README.md             # Hướng dẫn dự án
```

Bản làm việc có thể có `.vscode/`, `node_modules/`, `.env` và `.git/`. Không đóng gói các thư mục sinh tự động, cấu hình cá nhân không cần thiết hoặc tệp chứa bí mật. Cung cấp `.env.example` đã loại bỏ thông tin nhạy cảm nếu cần thiết lập môi trường mới.

## 6. Hướng dẫn cài đặt và chạy ứng dụng

Các lệnh dưới đây dành cho Windows PowerShell. Mở VS Code tại thư mục `vnab-project` (hoặc `source_code/Source` trong bản nộp). Mỗi khối khởi động dịch vụ được thực hiện trong một terminal riêng, bắt đầu tại thư mục gốc. Nếu Docker Compose đã khởi động một dịch vụ thì không chạy thêm bản local của dịch vụ đó.

### 6.1. Yêu cầu môi trường

- Node.js và npm (môi trường đã ghi nhận: Node.js 24.13.0, npm 11.6.2).
- Python 3.12 cho dịch vụ embedding.
- Docker Desktop có Docker Compose.
- Kết nối Internet khi cài thư viện, tải mô hình lần đầu hoặc sử dụng LLM bên ngoài.
- Dữ liệu cơ sở dữ liệu đã khởi tạo và cấu hình kết nối phù hợp.

### 6.2. Cấu hình môi trường

Tạo tệp `.env` cục bộ từ `.env.example` nếu bản bàn giao có cung cấp mẫu:

```powershell
Copy-Item .env.example .env
```

Điền thông tin kết nối PostgreSQL, địa chỉ dịch vụ embedding và các khóa API cần thiết theo tên biến trong cấu hình thực tế. Không ghi API key hoặc mật khẩu thật vào README, mã nguồn hay gói nộp. Rule-based không cần gọi LLM để trả lời; các nhánh RAG có sinh văn bản cần cấu hình nhà cung cấp tương ứng.

Nếu không có `.env.example`, cần bổ sung mẫu đã rà soát từ cấu hình gốc trước khi bàn giao; không đoán tên biến hoặc mật khẩu. Chỉ sao chép mẫu khi chưa có `.env` để tránh ghi đè cấu hình đang dùng.

### 6.3. Khởi động cơ sở dữ liệu

Từ thư mục gốc (nơi có `docker-compose.yml`):

```powershell
docker compose config --services
docker compose up -d db
docker compose ps
```

Kiểm tra các dịch vụ đã được Compose khởi động. Môi trường đã ghi nhận dùng PostgreSQL/pgvector với cơ sở dữ liệu `done_team_db`, cổng 5432 và Adminer cổng 8080 (nếu được bật). Nếu chỉ muốn chạy cơ sở dữ liệu trong cấu hình có nhiều dịch vụ, sử dụng tên dịch vụ DB thực tế từ `docker compose config --services`.

**Đối với máy mới:** Cần khởi tạo schema, migration và nạp dữ liệu nguồn/đoạn văn bản/vector theo tài nguyên, script hoặc bản dữ liệu được phép bàn giao trong dự án. Chỉ tạo schema không đủ để tra cứu. Nếu Compose đã tự nạp đủ dữ liệu thì không nạp lại. Không xóa volume, reset hoặc restore đè cơ sở dữ liệu đang sử dụng.

Bản README này chưa xác nhận được tên và thứ tự chạy các script nạp dữ liệu trong `database/` hoặc `backend/`. Nhóm cần bổ sung lệnh khởi tạo chính xác (hoặc hướng dẫn nhập bản dữ liệu được phép chia sẻ) trước khi nộp, để giảng viên có thể chạy trên máy mới.

### 6.4. Khởi động dịch vụ embedding (nếu chưa chạy qua Docker)

Mở terminal riêng tại thư mục gốc:

```powershell
Set-Location embedding_service
python -m venv .venv
```

Nếu thư mục có `requirements.txt` và `app.py` khai báo ứng dụng FastAPI là `app`, sử dụng:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8001
```

Nếu tên tệp phụ thuộc hoặc tên ứng dụng khác, sử dụng đúng cấu hình khởi động của dịch vụ trong repository. Lần khởi động đầu có thể cần tải mô hình BGE-M3. Kiểm tra dịch vụ tại `http://localhost:8001/docs` nếu OpenAPI được bật.

### 6.5. Khởi động Backend (nếu chưa chạy qua Docker)

Mở terminal riêng tại thư mục gốc:

```powershell
Set-Location backend
npm.cmd ci
$env:NORMALIZE_VN = "true"
npm.cmd run dev
```

`npm ci` sử dụng `package-lock.json`; nếu không có lockfile phù hợp, kiểm tra lại cấu hình phụ thuộc trước khi dùng `npm install`. Cờ `NORMALIZE_VN=true` là thiết lập chuẩn hóa tên đã được ghi nhận trong hồ sơ thực nghiệm.

Backend dự kiến hoạt động tại `http://localhost:3000`. Kiểm tra kết nối:

```powershell
Invoke-RestMethod http://localhost:3000/api/v1/health
```

Kỳ vọng `success = true`, `status = ok`, `db = connected`. Sau đó kiểm tra dữ liệu tỉnh/thành:

```powershell
Invoke-RestMethod http://localhost:3000/api/v1/provinces
```

Kết quả phải có đủ 8 tỉnh, thành phố trong phạm vi dự án. Nếu thiếu dữ liệu, kiểm tra bước 6.3 trước khi demo.

### 6.6. Khởi động Frontend (nếu chưa chạy qua Docker)

Mở terminal riêng tại thư mục gốc:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Mở địa chỉ Local được Vite in trên terminal (thường là `http://localhost:5173`). Nếu frontend không kết nối backend, kiểm tra cấu hình API base URL và cổng của hai dịch vụ. Nếu có phụ thuộc tại thư mục gốc, cài đặt theo `package.json` gốc trước khi chạy các thành phần cần chúng.

### 6.7. Kiểm tra và demo

| Dịch vụ | Địa chỉ dự kiến |
| --- | --- |
| Frontend | Địa chỉ Local do Vite hiển thị |
| Backend API | http://localhost:3000/api/v1 |
| Kiểm tra Backend | http://localhost:3000/api/v1/health |
| Dịch vụ embedding | http://localhost:8001 (endpoint `/embed`) |
| PostgreSQL | localhost:5432 |
| Adminer (nếu được bật) | http://localhost:8080 |

Trên website, chọn một tỉnh/thành, thực hiện câu hỏi tra cứu đơn vị hành chính cũ hoặc mới, xem câu trả lời và nguồn pháp lý. Dùng Rule-based cho kịch bản demo mặc định. Kiểm tra thêm các tình huống không tìm thấy hoặc cần làm rõ; không kỳ vọng mọi dạng câu hỏi đều được xử lý chính xác.

Để dừng dịch vụ chạy trực tiếp, nhấn `Ctrl+C` tại terminal tương ứng. Với dịch vụ Docker, chạy `docker compose stop` tại thư mục gốc. Không dùng tùy chọn xóa volume nếu muốn giữ dữ liệu.

## 7. Hướng dẫn phần nghiên cứu

Thư mục `research/` chứa notebook E1/E2 và các script đánh giá E3. E1 sử dụng bộ dữ liệu ViBidLQA có sẵn; E2 sử dụng tập con MRC của VNAB; E3 sử dụng API của hệ thống để đánh giá hỏi đáp đầu cuối.

| Phân tập VNAB | Full QA | MRC |
| --- | ---: | ---: |
| Huấn luyện | 199 | 126 |
| Phát triển | 50 | 37 |
| Kiểm thử chính | 76 | 29 |
| Thử thách | 24 | 0 |
| Tổng | 349 | 192 |

192 mẫu MRC là tập con của 349 mẫu Full QA, không phải dữ liệu bổ sung. Các kết quả chính thức được trình bày trong báo cáo. Dữ liệu test, đáp án chuẩn, đầu ra riêng tư và snapshot cơ sở dữ liệu được quản lý riêng; chỉ bàn giao theo quyền chia sẻ đã thống nhất. Không cần chạy lại quá trình huấn luyện hoặc kiểm thử chính thức để demo website.

## 8. Tài liệu và giới hạn

- Tài liệu thiết kế, API và các hướng dẫn kỹ thuật: thư mục `docs/`.
- Báo cáo Dự án CNTT: trình bày xây dựng VNAB, thực nghiệm E1–E3, ứng dụng và phân tích hạn chế.
- Hệ thống giới hạn trong phạm vi tám tỉnh/thành và dữ liệu sắp xếp năm 2025; chưa bảo đảm trả lời đúng mọi tình huống hoặc cập nhật mọi thay đổi hành chính sau đó.
- VNAB hiện là bộ dữ liệu nghiên cứu ban đầu, chưa bao phủ toàn bộ nguồn ánh xạ. E3 được đánh giá chủ yếu trong điều kiện cung cấp trước phạm vi địa phương.

## 9. Lưu ý đóng gói bản nộp ELIT

Đặt README.md trong `source_code/Source/` và bản `readme.txt` ở `source_code/`. Giữ mã nguồn cần chạy, tài nguyên khởi tạo DB, manifest phụ thuộc, notebook/script nghiên cứu và các tài liệu minh chứng được phép chia sẻ. Không đóng gói `node_modules/`, `.venv/`, `__pycache__/`, `dist/`, `build/`, `.git/`, `.env` chứa bí mật hoặc nhật ký debug không cần thiết. Không đưa dữ liệu kiểm thử riêng tư, khóa API, model weights hoặc bản dump nội bộ vào bản nộp nếu chưa được phép.

Trước khi nộp, cần xác nhận các lệnh trong phần 6 với cấu hình thực tế và chạy thử bản sao trên môi trường sạch. Hướng dẫn hiện được tổng hợp từ README gốc, cấu trúc thư mục được cung cấp, tài liệu API và hồ sơ bàn giao; chưa được chạy xác minh trên bản repository đầy đủ.

## Bàn giao và truy vết

- [Triển khai demo](research/reports/task12/reproducibility_guide.md) và [kiểm thử runtime](research/reports/task12/demo_test_report.md).
- Phục hồi kho ứng dụng vào DB demo mới theo Data/05_Demo_Database/README.md trong Data.zip nhận riêng qua kênh được phép. Dump demo và snapshot E3 V4 là hai artifact khác nhau.
- [Notebook và nguồn tái tạo tám hình](research/artifacts/final_report_figures/README.md). Notebook E1/E2 trong research/notebooks được bàn giao dưới dạng mã và hướng dẫn, output chi tiết tiếp tục quản lý riêng.
- Nguồn tích hợp: cấu hình demo và nghiên cứu đã nghiệm thu ở 4400392, README và phần frontend của d4682d2. Những thay đổi sau thử nghiệm trên tệp tham chiếu Execution Lock V4 được giữ trên research/dataset.

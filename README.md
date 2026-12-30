# Nhận diện và cảnh báo lừa đảo qua cuộc gọi, tin nhắn

Đồ án tốt nghiệp, Khoa Công nghệ Thông tin, Trường Đại học Nha Trang. Hệ thống dùng học sâu để nhận diện thủ đoạn, mức nguy cơ và cảnh báo sớm theo diễn biến hội thoại tiếng Việt và tiếng Anh.

> **Trạng thái:** đã có dữ liệu công khai, baseline, mã fine-tune encoder và mã mô hình GRU. Đã soạn 450 hội thoại tiếng Việt có nhãn nháp theo từng lượt; val và test đã được AI rà soát theo cảnh báo của công an ([đợt 1](annotation/nguon-vi-dot-1.md), [đợt 2](annotation/nguon-vi-dot-2.md)) nhưng chưa có người duyệt. Mô hình GRU đã chạy trên cả 450 hội thoại, kết quả còn tạm thời. Web đã nối với mô hình nhưng trọng số không nằm trong kho; chưa chép trọng số vào `models/web` thì API phân tích trả về mã 503.

## Công nghệ

| Phần | Lựa chọn |
|---|---|
| Mô hình | Python, PyTorch, Transformers (mmBERT, LFM2.5-Encoder, XLM-RoBERTa), GRU |
| Tiếng nói | PhoWhisper, Whisper qua faster-whisper |
| API | FastAPI, Pydantic |
| Giao diện | React, TypeScript, Vite |
| Hạ tầng | uv, Docker Compose, GitHub Actions; huấn luyện trên Google Colab |

## Cấu trúc

```
src/scam/        lõi dùng chung cho huấn luyện và web
web/backend/     API
web/frontend/    giao diện
notebooks/       notebook Colab, chỉ gọi mã trong src/
configs/         cấu hình thực nghiệm
annotation/      hội thoại tự soạn và trang gán nhãn
data/            dữ liệu (không đưa vào git)
experiments/     kết quả từng lần chạy (không đưa vào git)
tests/           kiểm thử
docs/  report/   đề cương, báo cáo
```

## Chạy bằng Docker

```powershell
docker compose up --build
```

Mở http://localhost:8088. Đổi cổng bằng `WEB_PORT` trong `.env` (xem `.env.example`).

## Đưa mô hình vào web

Trên Google Drive, mở thư mục một lần chạy có tệp `model.pt` trong `datn/experiments/hoi-thoai` (seed 42, bản `gru`). Chép ba tệp `model.pt`, `config.json`, `metrics.json` vào `models/web`, rồi khởi động lại API. Đổi thư mục bằng biến `SCAM_RUN_DIR`.

- Chạy không qua Docker thì cần thêm thư viện mô hình: `uv sync --extra web --extra data --extra ml`.
- Lần đầu cần mạng để tải tokenizer từ Hugging Face; các lần sau dùng bản đã lưu.
- Mức cảnh báo dùng đúng ngưỡng đã chọn trên tập val, để web khớp với kết quả đo.
- Mô hình mới học tiếng Việt, chưa được kiểm tra với tiếng Anh.

## Phát triển

Cần Python 3.11+, Node 22+ và [uv](https://docs.astral.sh/uv/getting-started/installation/).

```powershell
uv sync --extra web --extra data
```

```powershell
uv run uvicorn app.main:app --app-dir web/backend --reload --port 8010
```

Ở cửa sổ khác:

```powershell
npm --prefix web/frontend install
```

```powershell
npm --prefix web/frontend run dev
```

Mở http://localhost:5180. Tài liệu API: http://localhost:8010/api/docs.

Thư viện mô hình và tiếng nói cài riêng khi cần: `uv sync --extra web --extra ml --extra asr`.

## Kiểm tra trước khi commit

```powershell
uv run ruff check .
```

```powershell
uv run ruff format --check .
```

```powershell
uv run pytest
```

```powershell
npm --prefix web/frontend run lint
```

```powershell
npm --prefix web/frontend run build
```

GitHub Actions chạy lại các bước này và build Docker ở mỗi pull request.

## Huấn luyện trên Colab

1. Mở `notebooks/00_colab_setup.ipynb` trên Colab, chọn runtime có GPU.
2. Nếu kho riêng tư: tạo fine-grained token chỉ có quyền đọc *Contents* của kho này, lưu vào mục Secrets của Colab với tên `GITHUB_TOKEN`. Không dán token vào notebook.
3. Chạy lần lượt từng ô. Nếu dùng bản fork, sửa `REPO` ở ô đầu.

4. Huấn luyện và so sánh các encoder: `notebooks/01_encoder_giai_doan_1.ipynb`.
5. Mô hình GRU theo từng lượt nói: `notebooks/02_gru_hoi_thoai.ipynb`. Phần huấn luyện thật cần dữ liệu đã gán nhãn.

## Dữ liệu và baseline

```powershell
uv run python -m scam.data.public
```

```powershell
uv run python -m scam.models.baseline --data data/processed/public-v0-unseen.jsonl
```

```powershell
uv run python -m scam.models.evaluate
```

| Baseline TF-IDF | F1 vi | F1 en | Bắt được trên YouTube |
|---|---|---|---|
| `public-v0`: kịch bản đã gặp | 1,000 | 1,000 | 7/20 |
| `public-v0-unseen`: kịch bản chưa gặp | 0,965 | 0,958 | 3/20 |

Dữ liệu công khai chủ yếu do AI sinh, bản tiếng Việt là dịch máy. Điểm tuyệt đối ở dòng đầu cho thấy bài toán đó quá dễ, không phải mô hình tốt.

## Gán nhãn

Bộ nhãn theo [hướng dẫn gán nhãn](docs/Huong_dan_gan_nhan.docx). Tạo trang gán nhãn cho 50 hội thoại gán thử:

```powershell
uv run python -m scam.data.annotation annotation/pilot-v1.txt
```

Gửi `data/interim/gan-nhan/pilot-v1.html` cho từng người gán. Trang chạy không cần mạng, tự lưu và xuất ra tệp JSON. Người gán không mở `annotation/pilot-v1.txt` vì tệp này chứa nhãn nháp.

Khi có đủ hai tệp kết quả, tính độ đồng thuận và liệt kê các chỗ lệch:

```powershell
uv run python -m scam.data.agreement nguoi-1.json nguoi-2.json
```

Ghép các đợt thành tệp huấn luyện. Khi val và test chưa có người duyệt, lệnh chỉ tạo bản nháp `data/processed/vi-v2-nhap.jsonl`:

```powershell
uv run python -m scam.data.build annotation/pilot-v1.txt annotation/vi-dot-1.txt annotation/vi-dot-2.txt --draft
```

`label_source` ghi ai đã xem nhãn: `ai_draft`, `ai_reviewed` hoặc `human_reviewed`. Điểm đo trên bản nháp phải ghi rõ là chấm bằng nhãn do AI rà soát.

Kết quả tạm trên `vi-v2-nhap` (64 hội thoại test, trung bình ± độ lệch chuẩn của 3 seed, nhãn do AI rà soát):

| Mô hình | F1 mức nguy cơ | F1 thủ đoạn | Recall cảnh báo | Báo động giả | Cảnh báo trước yêu cầu |
|---|---|---|---|---|---|
| mmBERT + GRU | 0,747 ± 0,027 | 0,783 ± 0,019 | 0,958 ± 0,018 | 0,115 ± 0,065 | 0,333 ± 0,110 |
| mmBERT, không GRU | 0,565 ± 0,009 | 0,747 ± 0,042 | 0,906 ± 0,031 | 0,177 ± 0,036 | 0,354 ± 0,110 |
| XLM-R + GRU | 0,755 ± 0,012 | 0,726 ± 0,027 | 0,917 ± 0,048 | 0,115 ± 0,048 | 0,260 ± 0,036 |
| XLM-R, không GRU | 0,596 ± 0,015 | 0,680 ± 0,015 | 0,896 ± 0,048 | 0,156 ± 0,031 | 0,323 ± 0,036 |

GRU giúp rõ ở mức nguy cơ nhưng chưa giúp cảnh báo sớm hơn. Tập test của `vi-v1-nhap` và `vi-v2-nhap` khác nhau nên không so trực tiếp điểm hai bản.

Tập test của v2 khác v1 nên không so trực tiếp điểm hai bản.

## Quy ước

- Không commit thẳng vào `main`: tạo nhánh `feat/...`, `fix/...`, `exp/...` rồi mở pull request.
- Commit theo dạng `feat: ...`, `fix: ...`, `docs: ...`, `exp: ...`.
- Không đưa dữ liệu, bản ghi âm, trọng số hay khoá bí mật vào git.

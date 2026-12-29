---
name: datn-tong-quan
description: >-
  Bối cảnh, phạm vi, kiến trúc và lộ trình của đồ án tốt nghiệp nhận diện lừa đảo qua
  cuộc gọi/tin nhắn. Dùng khi bắt đầu một phần việc mới, lập kế hoạch, hỏi "làm gì tiếp",
  dựng cấu trúc thư mục, chọn công nghệ, hoặc khi cần kiểm tra một ý tưởng có nằm trong đề cương không.
---

# Tổng quan đồ án

Nguồn gốc của phạm vi là file `docs/De_cuong_DATN_*.docx`. Nếu skill này mâu thuẫn với đề cương thì theo đề cương.

## Đề cương bắt buộc

| Yêu cầu | Skill |
|---|---|
| Tập dữ liệu lừa đảo và bình thường, tiếng Việt và tiếng Anh | `datn-du-lieu` |
| Mô hình nhận diện **thủ đoạn** và **mức nguy cơ**; GRU theo dõi diễn biến | `datn-mo-hinh` |
| So sánh mmBERT với XLM-RoBERTa, đánh giá **từng ngôn ngữ** | `datn-mo-hinh` |
| PhoWhisper (Việt), Whisper (Anh) | `datn-asr` |
| Web nhận văn bản, tệp ghi âm, micro; hiển thị cảnh báo | `datn-web` |
| Phần lý thuyết và quyển báo cáo | `datn-bao-cao` |

Ứng dụng di động, nghe lén cuộc gọi thật, chặn số, ngôn ngữ thứ ba và tự huấn luyện ASR nằm ngoài đề cương. Có ý tưởng ngoài phạm vi thì ghi vào "hướng phát triển", không tự làm.

## Luồng xử lý

```
văn bản ───────────────┐
tệp ghi âm / micro ─ ASR ┴─> tách lượt nói ─> encoder (mmBERT | XLM-R) ─> GRU một chiều
                                              ─> thủ đoạn + mức nguy cơ sau mỗi lượt ─> cảnh báo
```

Tin nhắn đơn là hội thoại có một lượt, nên dùng chung một mô hình.

## Lộ trình

Mỗi bước có đầu ra kiểm chứng được. Làm một lát cắt mỏng chạy từ đầu đến cuối trước khi tối ưu từng phần.

1. **Chốt bộ nhãn** với giảng viên hướng dẫn: thủ đoạn, mức nguy cơ. Mọi bước sau phụ thuộc bước này.
2. **Dữ liệu v0**: chuyển nguồn công khai về một lược đồ, gán nhãn thử, đo độ đồng thuận.
3. **Baseline** TF-IDF + hồi quy logistic, để biết mô hình sâu có thực sự hơn không.
4. **Encoder**: fine-tune mmBERT và XLM-R cùng điều kiện.
5. **GRU** trên chuỗi lượt nói; đo khả năng cảnh báo sớm.
6. **ASR**, rồi đo mô hình phân loại trên văn bản do ASR sinh ra.
7. **Web** ghép toàn bộ.
8. **Báo cáo**: ghi số liệu và hình ngay từ bước 2, không dồn về cuối.

## Cấu trúc thư mục đề xuất

```
data/{raw,interim,processed}/   raw không bao giờ sửa tay
src/scam/{data,models,asr}/     mã dùng chung cho huấn luyện và web
configs/  notebooks/  tests/
experiments/                    mỗi lần chạy: config, seed, metrics.json
web/{backend,frontend}/
report/
```

Không đưa dữ liệu, bản ghi âm và trọng số vào git.

## Môi trường (kiểm tra ngày 2026-12-29)

- Máy cá nhân: Windows 11, Intel Iris Xe, **không có GPU NVIDIA**. Có Python 3.11, Node 22, Docker, ffmpeg.
- Vì vậy huấn luyện trên Colab/Kaggle; máy cá nhân lo dữ liệu, kiểm thử, suy luận CPU và web. Script phải nhận đường dẫn qua tham số và tiếp tục được từ checkpoint vì phiên cloud hay bị ngắt.
- Tạo venv riêng cho dự án và khoá phiên bản; không cài vào Python hệ thống.

## Skill có sẵn nên kết hợp

- Khám phá, thống kê dữ liệu: `data:explore-data`, `data:statistical-analysis`
- Biểu đồ: `dataviz`
- API: `backend-design:think-before-coding`, `backend-design:security-discipline`
- Giao diện: `frontend-design:frontend-design`
- Báo cáo và slide: `anthropic-skills:docx`, `anthropic-skills:pptx`

## Nguyên tắc

- Không bịa số liệu, kết quả hay trích dẫn. Chưa chạy thì ghi "chưa có".
- Sinh viên phải bảo vệ được mọi lựa chọn trước hội đồng: khi chọn kỹ thuật, nêu ngắn gọn lý do và phương án đã loại.

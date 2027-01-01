---
name: datn-mo-hinh
description: >-
  Xây dựng, huấn luyện, so sánh và đánh giá mô hình nhận diện thủ đoạn và mức nguy cơ lừa đảo:
  mmBERT, XLM-RoBERTa, GRU, baseline, cảnh báo sớm. Dùng khi viết mã PyTorch/Transformers,
  notebook Colab/Kaggle, chọn siêu tham số, chọn ngưỡng, tính F1, phân tích lỗi hay ablation.
---

# Mô hình và thực nghiệm

## Kiến trúc

1. **Encoder** biến mỗi lượt nói (không kèm vai, vì ASR không cung cấp) thành vector: `jhu-clsp/mmBERT-base` hoặc `FacebookAI/xlm-roberta-base`.
2. **GRU một chiều** chạy trên chuỗi vector. Không dùng BiGRU: nó nhìn thấy lượt nói tương lai nên kết quả "cảnh báo sớm" sẽ sai.
3. **Hai đầu ra tại mỗi lượt**: thủ đoạn (đa nhãn, `BCEWithLogitsLoss`) và mức nguy cơ 0–3 (cross-entropy; nếu dư thời gian thì thử loss thứ bậc).

Mã: `scam.models.conversation`, cấu hình `configs/conversation.toml`. Encoder và GRU được fine-tune chung, encoder dùng learning rate nhỏ hơn. `--context none` bỏ GRU để làm thí nghiệm đối chứng (E1/E2), `gru` là E3/E4. `gru-doan3` và `gru-doancuoc` thêm đầu ra dự báo (E6). Với hai bản này, điểm cảnh báo là giá trị lớn hơn giữa P(nguy cơ ≥ 2) và xác suất dự báo. So độ sớm giữa các bản bằng các cột có dấu *, vì chúng dùng cùng mức báo nhầm cho phép. Chỉ số nằm trong `scam.models.early_warning`.

Mặt nạ padding phải áp dụng cho cả loss lẫn metric. Viết test nhân quả: thay đổi lượt sau không được làm đổi dự đoán của lượt trước.

## Thông tin mô hình (đọc từ config ngày 2026-12-29)

| | mmBERT-base | mmBERT-small | XLM-R-base |
|---|---|---|---|
| `model_type` | modernbert | modernbert | xlm-roberta |
| Số lớp / hidden | 22 / 768 | 22 / 384 | 12 / 768 |
| Độ dài tối đa | 8192 | 8192 | 512 token hữu dụng |

- ModernBERT cần `transformers>=4.48`. API đổi giữa v4 và v5: khoá phiên bản và đọc tài liệu đúng bản đó thay vì viết theo trí nhớ.
- Dùng `AutoModel`/`AutoTokenizer` để hai encoder đi chung một đường mã. Không giả định có `token_type_ids`.
- Không có flash-attention thì dùng SDPA. T4 không hỗ trợ bf16 bằng phần cứng; nếu fp16 ra NaN thì chạy fp32 với batch nhỏ hơn.

- Ứng viên mới hơn: `LiquidAI/LFM2.5-Encoder-350M` (07/2026, 16 lớp / 1024, có tiếng Việt). Cần `trust_remote_code`, nên luôn khoá `revision`. mmBERT vẫn là mô hình chính và XLM-R là mốc so sánh theo đề cương; chỉ đổi mô hình chính khi có kết quả nhiều seed và giảng viên đồng ý.
- LFM2.5 phải nạp bằng `load_as = "masked_lm"`; dùng `AutoModel` trực tiếp sẽ khởi tạo ngẫu nhiên mọi trọng số mà chỉ cảnh báo. Luôn nạp encoder qua `load_encoder`, hàm này dừng nếu thiếu trọng số.
- Ba mô hình được cấu hình trong `configs/encoder.toml`, huấn luyện bằng `python -m scam.models.encoder`.

## So sánh công bằng

- Cùng dữ liệu, cách chia, `max_length`, cách pooling, đầu ra, ngân sách dò siêu tham số và tiêu chí dừng sớm. Mỗi encoder được dò learning rate riêng trong cùng lưới (gợi ý 1e-5 đến 5e-5).
- Ít nhất 3 seed; báo cáo trung bình ± độ lệch chuẩn. Chênh lệch nhỏ hơn dao động seed thì không kết luận "tốt hơn". Có thể thêm bootstrap theo hội thoại.
- So sánh cả số tham số, thời gian suy luận CPU và bộ nhớ, vì web chạy trên CPU.
- Lợi thế ngữ cảnh dài của mmBERT không thể hiện khi mã hoá từng lượt ngắn. Muốn kiểm chứng thì thêm thí nghiệm đưa cả hội thoại vào một chuỗi.

Các thí nghiệm tối thiểu:

| Mã | Mô hình | Trả lời câu hỏi |
|---|---|---|
| E0 | TF-IDF + hồi quy logistic | Có cần học sâu không? |
| E1 / E2 | mmBERT / XLM-R, từng lượt | Encoder nào tốt hơn? |
| E3 / E4 | E1 / E2 + GRU | Ngữ cảnh hội thoại giúp bao nhiêu? |
| E5 | Mô hình tốt nhất, văn bản từ ASR | Mất bao nhiêu khi dùng giọng nói? |
| E6 | E4 + dự báo 3 lượt tới hoặc cả cuộc | Cảnh báo trước yêu cầu được thêm bao nhiêu ở cùng mức báo nhầm? |

## Chỉ số

Luôn tách **vi**, **en** và chung; tách thêm theo `origin` khi đủ mẫu.

- Thủ đoạn: macro-F1, F1 từng nhãn.
- Mức nguy cơ: macro-F1, ma trận nhầm lẫn, quadratic weighted kappa.
- Phát hiện lừa đảo: precision, recall, PR-AUC. Không chỉ báo cáo accuracy.
- Cảnh báo sớm: tỷ lệ hội thoại lừa đảo được cảnh báo **trước** lượt yêu cầu tiền/OTP; số lượt đến cảnh báo đầu tiên (báo cáo kèm tỷ lệ bỏ sót); tỷ lệ hội thoại bình thường bị báo động ít nhất một lần.

Chọn ngưỡng trên **val**, cố định, rồi mới chạy test. Khi val bị tách hoàn toàn thì ngưỡng lấy điểm giữa, và ưu tiên so bằng PR-AUC vì F1 lúc đó phụ thuộc nhiều vào ngưỡng. Vẽ đường đánh đổi giữa độ sớm và báo động giả.

## Lưu vết thực nghiệm

Mỗi lần chạy lưu vào `experiments/<mã>-<seed>/`: config, phiên bản dữ liệu (hash), phiên bản thư viện, seed, `metrics.json`, dự đoán từng mẫu. Bảng trong báo cáo phải sinh từ các tệp này. Trên Colab, lưu checkpoint ra Drive.

Trước khi train thật: cho mô hình học thuộc một batch nhỏ. Loss không về gần 0 là có lỗi mã.

Nếu F1 trên test gần 1,0, hãy nghi ngờ rò rỉ hoặc dấu vết nguồn trước (xem `datn-du-lieu`): thử trên dữ liệu ngoài miền và xem từ có trọng số cao của E0.

Đọc tay ít nhất 50 lỗi sai, phân loại nguyên nhân và đưa vào báo cáo.

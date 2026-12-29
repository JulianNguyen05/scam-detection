---
name: datn-asr
description: >-
  Nhận dạng tiếng nói cho đồ án bằng PhoWhisper (tiếng Việt) và Whisper (tiếng Anh). Dùng khi xử lý
  tệp ghi âm, micro, ffmpeg, VAD, tách lượt nói, chọn ngôn ngữ, tính WER, tăng tốc CPU
  hoặc khi bản chép lời bị sai, lặp hay bịa câu.
---

# Nhận dạng tiếng nói

## Chọn mô hình

- Tiếng Việt: `vinai/PhoWhisper-{tiny,base,small,medium,large}`; tiếng Anh: `openai/whisper-*`.
- Bắt đầu với `base` hoặc `small`, đo WER và RTF trên máy thật rồi mới chọn. RTF = thời gian xử lý / độ dài âm thanh; micro cần RTF nhỏ hơn 1 rõ rệt.
- Suy luận CPU: `faster-whisper` với `compute_type="int8"`. PhoWhisper phát hành dạng Transformers nên phải chuyển sang CTranslate2 bằng `ct2-transformers-converter` từ kho chính thức của `vinai`. Các bản `*-ct2` trên Hub do bên thứ ba tải lên, tránh dùng cho kết quả báo cáo.
- Bản chuyển đổi cần đủ tệp tokenizer và preprocessor. So sánh đầu ra với bản gốc trên vài tệp trước khi tin dùng.

## Chọn ngôn ngữ

Cho người dùng chọn Việt / Anh, mặc định tiếng Việt. Nếu có "tự động", dùng Whisper đa ngữ (không phải bản `.en`) để nhận ngôn ngữ, rồi chuyển sang mô hình tương ứng. Không dùng PhoWhisper để nhận ngôn ngữ vì nó đã fine-tune cho tiếng Việt. Luôn truyền `language` và `task="transcribe"` để không bị dịch nhầm.

## Tiền xử lý

```bash
ffmpeg -i input -ac 1 -ar 16000 -c:a pcm_s16le output.wav
```

Gọi ffmpeg bằng danh sách tham số, không ghép chuỗi shell với tên tệp người dùng. Nếu tệp stereo có mỗi bên một kênh thì tách kênh **trước** khi trộn mono: đó là cách phân vai rẻ và chính xác nhất.

Whisper hay bịa hoặc lặp câu ở đoạn im lặng và nhiễu. Bật VAD, `condition_on_previous_text=False`, và bỏ đoạn có xác suất không-lời-nói cao.

## Từ bản chép lời sang lượt nói

ASR không cho biết ai đang nói, trong khi mô hình phân loại nhận lượt nói có vai. Phân tách người nói tự động không có trong đề cương, nên:

1. Tách theo khoảng lặng của VAD, gộp đoạn quá ngắn.
2. Dùng vai `unknown` khi không biết người nói. Huấn luyện với **speaker dropout** (thay ngẫu nhiên vai bằng `unknown`) để mô hình chịu được đầu vào này. Trong dữ liệu gốc vẫn lưu vai thật.
3. Cách chia đoạn khi chạy thật cũng cần được mô phỏng lúc đánh giá.

## Micro gần thời gian thực

Whisper không phải mô hình streaming. Dùng VAD để cắt câu; khi có khoảng lặng thì chép lời cả đoạn và chỉ gửi văn bản **đã chốt** vào GRU. Văn bản tạm chỉ để hiển thị, vì đưa vào GRU sẽ làm trạng thái bị cộng dồn sai. Đặt độ dài tối đa cho một đoạn để không chờ mãi.

## Đánh giá

- WER riêng từng ngôn ngữ, cùng một phép chuẩn hoá cho bản chuẩn và bản đoán (NFC, chữ thường, bỏ dấu câu, thống nhất cách viết số). Ghi rõ phép chuẩn hoá. Tiếng Việt viết theo âm tiết nên WER thực chất là tỷ lệ lỗi âm tiết.
- Thêm điều kiện giống điện thoại: hạ xuống 8 kHz rồi nâng lại 16 kHz, thêm nhiễu.
- Quan trọng nhất với đồ án: F1 phân loại giảm bao nhiêu giữa văn bản chuẩn và văn bản ASR. Xem riêng các từ khoá như OTP, tên ngân hàng, số tiền.
- Giọng TTS sạch hơn cuộc gọi thật; nếu dùng thì nói rõ trong báo cáo. Bản ghi người thật cần có sự đồng ý.

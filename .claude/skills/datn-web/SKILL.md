---
name: datn-web
description: >-
  Xây dựng ứng dụng web của đồ án: nhập văn bản, tải tệp ghi âm, thu micro và hiển thị cảnh báo lừa đảo.
  Dùng khi làm API FastAPI, WebSocket, giao diện, tích hợp mô hình vào web, thiết kế thẻ cảnh báo,
  Docker hoặc chuẩn bị demo cho hội đồng.
---

# Ứng dụng web

Đề cương không chỉ định công nghệ. Mặc định đề xuất: **FastAPI** (chung Python với mô hình) và frontend **React + Vite + TypeScript**. Người dùng chọn khác thì theo họ. Chưa cần cơ sở dữ liệu hay đăng nhập vì đề cương không yêu cầu.

## Giao diện lập trình

| Đường dẫn | Đầu vào | Đầu ra |
|---|---|---|
| `POST /api/analyze/text` | văn bản hoặc danh sách lượt, `lang` | kết quả phân tích |
| `POST /api/analyze/audio` | tệp âm thanh, `lang` | bản chép lời + kết quả phân tích |
| `WS /api/stream` | PCM 16 kHz mono | sự kiện `partial`, `final`, `risk`, `error` |
| `GET /api/health` | | mô hình đã nạp chưa |

```json
{"model_version":"...","overall_risk":3,"first_alert_turn":4,
 "turns":[{"index":0,"text":"...","risk":1,"risk_score":0.42,
           "tactics":[{"id":"gia_danh","score":0.91}]}]}
```

Ba đầu vào phải đi qua cùng một hàm `analyze(turns)`. Tầng mô hình nằm trong `src/scam`, không phụ thuộc web, để kết quả demo khớp kết quả đo.

## Lỗi hay gặp

- Nạp mô hình một lần khi khởi động (lifespan). Suy luận là việc nặng CPU, chạy trong threadpool và giới hạn số việc đồng thời để không khoá event loop.
- Micro chỉ hoạt động trên `localhost` hoặc HTTPS. Demo bằng điện thoại qua IP nội bộ sẽ không xin được quyền.
- Các mảnh của `MediaRecorder` không giải mã độc lập được vì chỉ mảnh đầu có header. Khi cần streaming, dùng `AudioWorklet` gửi PCM16.
- Trình duyệt thường thu ở 48 kHz; phải hạ xuống 16 kHz.
- Mỗi kết nối WebSocket giữ trạng thái GRU riêng, giải phóng khi ngắt.
- Micro không nghe được đầu dây bên kia của cuộc gọi trên cùng điện thoại. Kịch bản demo là bật loa ngoài cạnh máy tính; nêu giới hạn này trong báo cáo.

## Hiển thị cảnh báo

Người xem có thể đang hoảng, có thể là người lớn tuổi. Thứ tự thông tin:

1. Mức nguy cơ bằng chữ lớn, kèm màu **và** biểu tượng, không chỉ dựa vào màu.
2. Việc cần làm ngay: "Cúp máy. Không đọc mã OTP. Tự gọi lại số chính thức của ngân hàng."
3. Lý do: các thủ đoạn phát hiện được, chỉ vào đúng câu nói.
4. Biểu đồ nguy cơ theo từng lượt.

- Mức thấp ghi "Chưa phát hiện dấu hiệu lừa đảo", không ghi "An toàn", vì mô hình có thể bỏ sót. Luôn có ghi chú kết quả chỉ để tham khảo.
- Không hiển thị điểm như xác suất nếu chưa hiệu chỉnh (calibration).
- Khi streaming, giữ mức cảnh báo cao nhất đã đạt để màn hình không nhấp nháy; mức hiện tại hiển thị riêng.
- Có trạng thái đang xử lý, lỗi, không có tiếng nói, bị từ chối quyền micro.

## An toàn và riêng tư

- Nội dung cuộc gọi là dữ liệu nhạy cảm: xử lý trong bộ nhớ hoặc tệp tạm và xoá ngay kể cả khi lỗi; không ghi nội dung vào log; mặc định không lưu; không gửi sang dịch vụ ngoài.
- Giới hạn kích thước, thời lượng tệp và độ dài văn bản; xác định định dạng bằng ffprobe chứ không theo phần mở rộng; đặt timeout cho ffmpeg.
- Hiển thị văn bản người dùng dưới dạng text, không chèn HTML. Không biến link trong tin nhắn lừa đảo thành link bấm được.

## Kiểm tra trước demo

Chạy thật trong trình duyệt cả ba đầu vào, hai ngôn ngữ, có mẫu lừa đảo lẫn bình thường. Chuẩn bị trọng số tải sẵn để chạy không cần mạng, tệp âm thanh mẫu và video dự phòng.

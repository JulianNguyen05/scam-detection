---
name: datn-bao-cao
description: >-
  Viết quyển báo cáo, phần tổng quan lý thuyết, tài liệu tham khảo, slide và chuẩn bị bảo vệ đồ án
  tốt nghiệp tại Trường Đại học Nha Trang. Dùng khi viết hoặc sửa chương, trích dẫn bài báo,
  lập bảng kết quả, làm slide hoặc luyện trả lời câu hỏi hội đồng.
---

# Báo cáo và bảo vệ

Chưa có mẫu trình bày chính thức trong dự án. Trước khi xuất Word, hỏi sinh viên mẫu của Khoa CNTT (lề, phông, kiểu trích dẫn, giới hạn trang) và đặt vào `docs/`. Không tự khẳng định quy định của trường.

## Dàn ý đề xuất

1. **Giới thiệu**: bối cảnh, mục đích, phạm vi, đóng góp.
2. **Cơ sở lý thuyết**: lừa đảo và thủ đoạn phổ biến; phân loại văn bản; Transformer, XLM-R, mmBERT; GRU; Whisper, PhoWhisper; công trình liên quan.
3. **Dữ liệu và phương pháp**: thu thập, nhãn, độ đồng thuận, chia tập; kiến trúc; hàm mất mát.
4. **Thực nghiệm**: thiết lập, so sánh encoder theo từng ngôn ngữ, tác dụng của GRU, cảnh báo sớm, ảnh hưởng ASR, phân tích lỗi.
5. **Ứng dụng web**: yêu cầu, thiết kế, giao diện, kiểm thử.
6. **Kết luận**: đối chiếu từng yêu cầu của đề cương, hạn chế, hướng phát triển.

## Tài liệu chính trong đề cương

- mmBERT: Marone et al. (2025), arXiv:2509.06888
- PhoWhisper: Le et al. (2024), arXiv:2406.02555
- Cảnh báo lừa đảo thời gian thực bằng LLM: Shen et al. (2025), arXiv:2502.03964
- Whisper: Radford et al. (2022), arXiv:2212.04356

Cần bổ sung nguồn gốc cho XLM-RoBERTa, GRU, Transformer, ModernBERT và các bộ dữ liệu đã dùng. Mở trang bài báo để xác minh tác giả, năm, mã arXiv và nội dung trước khi trích dẫn. Số liệu tội phạm lừa đảo lấy từ nguồn chính thức, kèm URL và ngày truy cập.

## Cách viết

- Tiếng Việt học thuật, câu ngắn. Thuật ngữ lần đầu ghi tiếng Việt kèm tiếng Anh, sau đó dùng thống nhất.
- Mỗi con số thực nghiệm phải truy được về tệp trong `experiments/`. Chỗ chưa có ghi `[CHƯA CÓ SỐ LIỆU]`, không điền số ước lượng.
- Mọi bảng, hình có số, tên và được nhắc trong bài. Bảng so sánh ghi trung bình ± độ lệch chuẩn, số seed và số mẫu test.
- Phân biệt điều nhóm tác giả khác công bố với điều đồ án tự đo.
- Nêu thẳng hạn chế: dữ liệu tổng hợp, ít cuộc gọi thật, giọng vùng miền.
- Viết nháp để sinh viên hiểu và sửa lại bằng lời của mình. Khai báo dùng AI, kể cả dữ liệu do AI sinh, theo quy định của trường.

Dùng `anthropic-skills:docx` để tạo Word, `anthropic-skills:pptx` cho slide, `dataviz` cho biểu đồ.

## Câu hỏi hội đồng nên chuẩn bị

- Vì sao dùng GRU mà không đưa cả hội thoại vào mmBERT, khi mmBERT nhận 8192 token?
- Vì sao mmBERT mà không phải PhoBERT hay gọi API LLM?
- Dữ liệu tổng hợp có phản ánh cuộc gọi thật không? Làm sao biết không rò rỉ?
- Báo động giả ảnh hưởng người dùng thế nào? Ngưỡng chọn ra sao?
- ASR sai thì hệ thống còn đúng không?
- Kẻ lừa đảo đổi kịch bản thì sao?
- Quyền riêng tư của nội dung cuộc gọi được xử lý thế nào?

Trả lời bằng kết quả của chính đồ án; câu nào chưa có bằng chứng thì đề xuất thí nghiệm bổ sung.

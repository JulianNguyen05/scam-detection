---
name: datn-du-lieu
description: >-
  Thu thập, chuẩn hoá, sinh, gán nhãn, chia tập và kiểm tra dữ liệu hội thoại/tin nhắn lừa đảo
  tiếng Việt và tiếng Anh cho đồ án. Dùng mỗi khi đụng tới dataset, nhãn thủ đoạn, mức nguy cơ,
  tập train/val/test, dữ liệu tổng hợp bằng LLM, dịch dữ liệu, mất cân bằng lớp hoặc rò rỉ dữ liệu.
---

# Dữ liệu

Chất lượng tập dữ liệu quyết định giá trị đồ án hơn kiến trúc mô hình. Rủi ro lớn nhất là mô hình học "dấu vết nguồn" (văn phong LLM, câu dịch) thay vì học dấu hiệu lừa đảo.

## Nguồn công khai trên Hugging Face (đã khảo sát ngày 2026-12-29)

| Dataset | Ngôn ngữ | Số dòng | Lưu ý |
|---|---|---|---|
| `BothBosu/scam-dialogue` | en | 1600 | Tổng hợp |
| `BothBosu/single-agent-scam-conversations` | en | 1600 | Tổng hợp; trùng nhiều với các bộ khác |
| `BothBosu/multi-agent-scam-conversation` | en | 1600 | Tổng hợp |
| `adamtc/scam_dialogues` | vi | 3840 | **Bản dịch máy phần train của ba bộ trên**, thứ tự đã xáo trộn |
| `BothBosu/youtube-scam-conversations` | en | 20 | Toàn lừa đảo; chỉ dùng kiểm tra ngoài miền |

Không dùng cách chia train/test có sẵn vì bị rò rỉ. `python -m scam.data.public` tải đúng phiên bản, khử trùng, ghép bản dịch với bản gốc, gom nhóm và tạo hai tập:

- `public-v0.jsonl`: test cùng kịch bản với train. TF-IDF đã đạt F1 1,0 nên tập này **không phân biệt được mô hình**.
- `public-v0-unseen.jsonl`: test gồm kịch bản bị giấu (support, reward, insurance, delivery). Dùng tập này để so sánh.

Trong các nguồn này mỗi kịch bản chỉ thuộc một lớp (refund luôn lừa đảo, insurance luôn bình thường), nên mô hình dễ học chủ đề thay vì thủ đoạn. Dữ liệu tự xây phải có **cùng chủ đề ở cả hai lớp**.

Các nguồn này chủ yếu là kịch bản Mỹ (SSN, refund, tech support). Kịch bản Việt Nam như giả danh công an, "con đang cấp cứu", định danh VNeID, khoá SIM, việc nhẹ lương cao, shipper giả phải tự xây từ cảnh báo của cơ quan chức năng và báo chí. Lưu URL nguồn cho từng kịch bản.

`Suspect` / `Innocent` làm lộ nhãn: đổi mọi vai về `caller` / `receiver`.

## Lược đồ chung (JSONL, mỗi dòng một hội thoại)

```json
{"id":"vi-000123","group_id":"kb-cong-an-07","lang":"vi","channel":"call",
 "source":"tu-soan","origin":"real|synthetic|translated","is_scam":1,"split":"train",
 "turns":[{"speaker":"caller","text":"...","tactics":["gia_danh"],"risk":1}]}
```

`group_id` nối mọi biến thể của cùng một kịch bản: bản dịch, bản diễn đạt lại, bản sinh từ cùng prompt.

## Nhãn đề xuất, cần giảng viên duyệt

Thủ đoạn là **đa nhãn** ở mức lượt nói: `gia_danh` (mạo danh), `de_doa` (đe doạ), `khan_cap` (thúc ép), `du_loi` (hứa lợi ích), `yeu_cau_thong_tin` (OTP, mật khẩu, giấy tờ), `yeu_cau_tien`, `cai_ung_dung` (cài app, bấm link), `co_lap` (giữ bí mật, không gọi người thân).

Lượt chưa gán nhãn để `tactics` và `risk` là `null`, không mặc định là an toàn. Vai không rõ ghi `unknown`.

Mức nguy cơ là nhãn thứ bậc, tính trên **toàn bộ hội thoại đến lượt hiện tại**, không dùng thông tin tương lai: 0 an toàn, 1 đáng ngờ, 2 nguy cơ cao, 3 nguy hiểm (đang bị yêu cầu tiền, OTP hoặc cài app trong bối cảnh lừa đảo).

Viết hướng dẫn gán nhãn có ví dụ biên. Cho hai người gán chung một mẫu nhỏ, báo cáo Cohen's kappa từng nhãn, sửa hướng dẫn rồi mới gán hàng loạt. LLM có thể gán nháp, nhưng val/test phải có người duyệt.

## Mẫu bình thường phải khó

Cần cả cuộc gọi hợp lệ có từ khoá nhạy cảm: ngân hàng xác minh giao dịch, shipper thật thu COD, công an phường hẹn làm căn cước, người thân nhờ chuyển tiền, tin OTP thật. Thiếu chúng, mô hình chỉ học từ khoá và báo động giả liên tục.

## Chia tập

- Chia theo `group_id`, không theo dòng; phân tầng theo `lang` và `is_scam`.
- Loại trùng và gần trùng **trước** khi chia. Tăng cường dữ liệu **sau** khi chia và chỉ trên train.
- Bản Việt và bản Anh của một hội thoại phải cùng tập.
- Giữ test càng "thật" càng tốt và báo cáo riêng theo `origin`. Khoá test từ sớm, không chỉnh mô hình theo test.
- Cân đối nguồn giữa hai lớp trong từng ngôn ngữ. Nếu một nguồn chỉ có một lớp, bộ phân loại sẽ học nguồn.

Sau mỗi lần tạo dữ liệu, chạy (chỉ cần thư viện chuẩn Python):

```bash
python .claude/skills/datn-du-lieu/scripts/check_dataset.py data/processed/all.jsonl
```

Script kiểm tra lược đồ, rò rỉ giữa các tập và nguồn chỉ có một lớp; mã thoát 1 khi có lỗi. Nó chỉ bắt trùng sau chuẩn hoá, không bắt gần trùng hay bản dịch thiếu `group_id`.

## Văn bản và riêng tư

- Chuẩn hoá Unicode **NFC**. Giữ dấu và teencode. Encoder dùng subword nên không cần tách từ tiếng Việt.
- Che tên, số điện thoại, số tài khoản, CCCD thật bằng dữ liệu giả cùng dạng, không dùng `[PHONE]` chỉ ở một lớp vì sẽ thành dấu vết.
- Chỉ sinh kịch bản đủ để nhận diện; không dùng tên người thật.
- Ghi thống kê theo ngôn ngữ × lớp × nguồn × tập để đưa vào báo cáo.

## Dữ liệu tự soạn

- `annotation/pilot-v1.txt` (50 hội thoại, chỉ train) và `annotation/vi-dot-1.txt` (200: train 140, val 28, test 32). Đợt mới là một tệp `vi-dot-N.txt` riêng.
- Mỗi tình huống `## kịch_bản tình_huống tập` có 2 lừa đảo và 2 bình thường, nằm trọn trong một tập. Tên tổ chức giả phải xuất hiện ở cả hai lớp.
- Tệp nguồn chỉ ghi thủ đoạn; `RiskRule` trong `scam.data.annotation` tính mức nguy cơ. `R+` là người nghe xác nhận đúng việc của mình, `otp` là đòi OTP, mật khẩu, PIN, CVV.
- `python -m scam.data.annotation annotation/vi-dot-1.txt --review` tạo trang duyệt val/test; `python -m scam.data.build <các nguồn> --review <json>` tạo `vi-v3.jsonl`. Lệnh từ chối val/test chưa có người duyệt, trừ khi thêm `--draft`; thêm `--public data/processed/public-v0-unseen.jsonl` để trộn dữ liệu công khai (chỉ có nhãn cả cuộc, chấm riêng) (tệp `vi-v3-nhap.jsonl`).
- Đợt 1 đã được AI rà soát (`ai_reviewed`, `annotation/vi-dot-1.ra-soat-ai.json`); đổi nhãn val/test thì phải rà soát lại. Không ghi AI rà soát thành người duyệt.
- Đợt 2 (`annotation/vi-dot-2.txt`): hội thoại dài, nhiều Cô lập, cuộc bình thường gấp thật; cũng chỉ `ai_reviewed`.
- Nguồn cảnh báo theo từng tình huống: `annotation/nguon-vi-dot-1.md`, `annotation/nguon-vi-dot-2.md`.
- Lượt giục hoặc nhắc lại một yêu cầu thì gán lại nhãn của yêu cầu đó.
- Người soạn và người gán nháp là AI. Báo cáo phải ghi rõ, và cần thêm hội thoại thật để kiểm tra ngoài miền.

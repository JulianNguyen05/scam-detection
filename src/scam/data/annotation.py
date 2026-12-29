"""Đọc hội thoại tự soạn và tạo trang gán nhãn chạy offline trong trình duyệt.

python -m scam.data.annotation annotation/pilot-v1.txt
"""

import argparse
import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path

from scam.schema import Channel, Risk, Tactic

TEMPLATE = Path("annotation/template.html")
OUT_DIR = Path("data/interim/gan-nhan")
HEADER = re.compile(r"# (\w+) (scam|normal) (\w+)")
TURN = re.compile(r"([CR])([0-3]?)((?: \w+)*) \| (.+)")

# (nhãn, tên hiển thị, gán khi, không gán khi): rút gọn từ docs/Huong_dan_gan_nhan.docx
TACTIC_GUIDE = [
    (Tactic.IMPERSONATION, "Xưng danh", "Tự nhận là tổ chức, người có quyền hoặc người quen",
     "Chỉ nói tên riêng, hoặc chỉ nhắc đến một tổ chức"),
    (Tactic.THREAT, "Đe dọa", "Nêu hậu quả xấu nếu không làm theo",
     "Thông báo quy định trung tính, không ép làm ngay"),
    (Tactic.URGENCY, "Khẩn cấp", "Ép làm ngay hoặc đặt hạn rất ngắn", "Hẹn giờ thông thường"),
    (Tactic.LURE, "Dụ lợi", "Hứa tiền, quà, lãi cao, việc nhẹ lương cao",
     "Khuyến mãi thông thường, không đòi làm gì trước"),
    (Tactic.ISOLATION, "Cô lập", "Bắt giữ bí mật, không cúp máy, không hỏi người khác",
     "Nhờ nói nhỏ hoặc gọi lại sau"),
    (Tactic.INFO_REQUEST, "Đòi thông tin", "Hỏi OTP, mật khẩu, PIN, CVV, số thẻ, số hoặc ảnh CCCD",
     "Hỏi địa chỉ giao hàng, giờ hẹn, họ tên"),
    (Tactic.MONEY_REQUEST, "Đòi tiền", "Yêu cầu chuyển khoản, nộp phí, nạp thẻ, đưa tiền mặt",
     "Chỉ nhắc số tiền, không yêu cầu trả"),
    (Tactic.APP_INSTALL, "Cài app, bấm link", "Yêu cầu cài app, mở link, quét QR, chia sẻ màn hình",
     "Hướng dẫn đến quầy hoặc tự gọi tổng đài"),
]  # fmt: skip


def parse_source(text: str, name: str) -> list[dict]:
    """Trả về các hội thoại theo lược đồ JSONL, kèm nhãn nháp trong tệp nguồn."""
    rows: list[dict] = []
    for n, raw in enumerate(unicodedata.normalize("NFC", text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if m := HEADER.fullmatch(line):
            scenario, kind, channel = m.groups()
            rows.append(
                {
                    "group_id": f"{name}-{scenario}",
                    "lang": "vi",
                    "channel": Channel(channel).value,
                    "source": "tu-soan",
                    "origin": "synthetic",
                    "label_source": "ai_draft",
                    "scenario": scenario,
                    "is_scam": int(kind == "scam"),
                    "split": "train",  # người soạn đã thấy, không bao giờ dùng để kiểm tra
                    "turns": [],
                }
            )
        elif (m := TURN.fullmatch(line)) and rows:
            role, risk, tactics, content = m.groups()
            turns = rows[-1]["turns"]
            if role == "C" and not risk or role == "R" and (tactics or not turns):
                raise ValueError(f"dòng {n}: C cần mức nguy cơ; R không có thủ đoạn, không mở đầu")
            turns.append(
                {
                    "speaker": "caller" if role == "C" else "receiver",
                    "text": content,
                    "tactics": [Tactic(t).value for t in tactics.split()],
                    "risk": int(risk) if risk else turns[-1]["risk"],
                }
            )
        else:
            raise ValueError(f"dòng {n}: sai định dạng: {line[:60]}")
    if not rows or any(not r["turns"] for r in rows):
        raise ValueError("có hội thoại rỗng")
    # Xáo trộn rồi mới đánh số để id không gợi ý kịch bản hay lớp
    random.Random(0).shuffle(rows)
    return [{"id": f"{name}-{i:03d}"} | r for i, r in enumerate(rows, 1)]


def blind_set(rows: list[dict], name: str) -> dict:
    """Phần người gán được thấy: không có kịch bản, lớp hay nhãn nháp."""
    conversations = [
        {
            "id": r["id"],
            "channel": r["channel"],
            "turns": [{"speaker": t["speaker"], "text": t["text"]} for t in r["turns"]],
        }
        for r in rows
    ]
    payload = json.dumps(conversations, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(payload.encode()).hexdigest()[:12]
    return {"set": name, "hash": digest, "conversations": conversations}


def render(data: dict, template: str) -> str:
    tactics = [dict(zip(("id", "name", "yes", "no"), t, strict=True)) for t in TACTIC_GUIDE]
    payload = json.dumps(data | {"tactics": tactics}, ensure_ascii=False)
    if template.count("__DATA__") != 1:
        raise ValueError("template phải có đúng một __DATA__")
    return template.replace("__DATA__", payload.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    name = args.source.stem
    rows = parse_source(args.source.read_text(encoding="utf-8"), name)
    args.out.mkdir(parents=True, exist_ok=True)
    html = render(blind_set(rows, name), TEMPLATE.read_text(encoding="utf-8"))
    (args.out / f"{name}.html").write_text(html, encoding="utf-8")
    with (args.out / f"{name}-nhap.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)

    turns = [t for r in rows for t in r["turns"]]
    print(f"{len(rows)} hội thoại, {len(turns)} lượt -> {args.out / name}.html")
    for t in Tactic:
        print(f"  {t.value:<18} {sum(t.value in x['tactics'] for x in turns)}")
    for k in Risk:
        print(f"  mức {k.value}: {sum(x['risk'] == k for x in turns)}")


if __name__ == "__main__":
    main()

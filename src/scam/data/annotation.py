"""Đọc hội thoại tự soạn và tạo trang gán nhãn chạy offline trong trình duyệt.

python -m scam.data.annotation annotation/pilot-v1.txt
python -m scam.data.annotation annotation/vi-dot-1.txt --review   # duyệt nhãn nháp val và test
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
GROUP = re.compile(r"## (\w+)(?: (\w+))? (train|val|test)")
HEADER = re.compile(r"# (scam|normal) (\w+)")
TURN = re.compile(r"([CR])(\+?)((?: \w+)*) \| (.+)")

# (nhãn, tên hiển thị, gán khi, không gán khi): rút gọn từ docs/Huong_dan_gan_nhan.docx
TACTIC_GUIDE = [
    (Tactic.IMPERSONATION, "Xưng danh", "Tự nhận là tổ chức, người có quyền hoặc người quen",
     "Chỉ nói tên riêng, nói chung chung như “bên em”, “shop mình”, hoặc chỉ nhắc đến một tổ chức"),
    (Tactic.THREAT, "Đe dọa", "Nêu hậu quả xấu nếu không làm theo",
     "Thông báo quy định trung tính; dọa mất suất, mất ưu đãi (gán Khẩn cấp)"),
    (Tactic.URGENCY, "Khẩn cấp", "Giục người nghe làm ngay hoặc đặt hạn rất ngắn",
     "Hẹn giờ thông thường; chỉ kể một việc gấp mà không giục người nghe"),
    (Tactic.LURE, "Dụ lợi", "Hứa tiền, quà, lãi cao, việc nhẹ lương cao",
     "Khuyến mãi thông thường, không đòi làm gì trước"),
    (Tactic.ISOLATION, "Cô lập", "Bắt giữ bí mật, không cúp máy, không hỏi người khác",
     "Nhờ nói nhỏ hoặc gọi lại sau"),
    (Tactic.INFO_REQUEST, "Đòi thông tin", "Hỏi OTP, mật khẩu, PIN, CVV, số thẻ, số hoặc ảnh CCCD",
     "Hỏi địa chỉ giao hàng, giờ hẹn, họ tên"),
    (Tactic.MONEY_REQUEST, "Đòi tiền", "Yêu cầu chuyển khoản, nộp phí, nạp thẻ, đưa tiền mặt; "
     "nhắc nợ, báo số tiền phải trả",
     "Chỉ nhắc số tiền mà người nghe không phải trả"),
    (Tactic.APP_INSTALL, "Cài app, bấm link", "Yêu cầu cài app, mở link, quét QR, chia sẻ màn hình",
     "Hướng dẫn đến quầy hoặc tự gọi tổng đài"),
]  # fmt: skip


PRESSURE = {Tactic.THREAT, Tactic.URGENCY, Tactic.LURE, Tactic.ISOLATION}
HARMFUL = {Tactic.INFO_REQUEST, Tactic.MONEY_REQUEST, Tactic.APP_INSTALL}
SECRET = "otp"  # viết trong tệp nguồn thay cho yeu_cau_thong_tin khi đòi OTP, mật khẩu, PIN, CVV


class RiskRule:
    """Bốn câu hỏi về mức nguy cơ trong docs/Huong_dan_gan_nhan.docx, tính dồn qua từng lượt."""

    def __init__(self):
        self.seen: set[Tactic] = set()
        self.secret = self.confirmed = False
        self.risk = 0

    def update(self, tactics=(), secret: bool = False, confirmed: bool = False) -> int:
        self.seen.update(tactics)
        self.secret |= secret
        self.confirmed |= confirmed
        pressure, harmful = self.seen & PRESSURE, self.seen & HARMFUL
        if self.secret or harmful and pressure:
            level = 3
        elif pressure and len(self.seen & (PRESSURE | {Tactic.IMPERSONATION})) >= 2:
            level = 2
        else:
            level = int(bool(pressure) or bool(harmful) and not self.confirmed)
        # Mức không giảm, trừ 1 về 0 khi người nghe xác nhận đúng việc của mình
        self.risk = level if self.risk == 1 else max(self.risk, level)
        return self.risk


def parse_source(text: str, name: str) -> list[dict]:
    """Trả về các hội thoại theo lược đồ JSONL, kèm nhãn nháp trong tệp nguồn."""
    rows: list[dict] = []
    group, splits = None, {}
    for n, raw in enumerate(unicodedata.normalize("NFC", text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if m := GROUP.fullmatch(line):
            scenario, situation, split = m.groups()
            group = f"{name}-{scenario}" + (f"-{situation}" if situation else "")
            if group in splits:
                raise ValueError(f"dòng {n}: nhóm {group} khai báo hai lần")
            splits[group] = split
        elif (m := HEADER.fullmatch(line)) and group:
            rows.append(
                {
                    "group_id": group,
                    "lang": "vi",
                    "channel": Channel(m[2]).value,
                    "source": "tu-soan",
                    "origin": "synthetic",
                    "label_source": "ai_draft",
                    "scenario": scenario,
                    "is_scam": int(m[1] == "scam"),
                    "split": splits[group],
                    "turns": [],
                }
            )
            rule = RiskRule()
        elif (m := TURN.fullmatch(line)) and rows:
            role, confirmed, labels, content = m.groups()
            turns, labels = rows[-1]["turns"], labels.split()
            if role == "C" and confirmed or role == "R" and (labels or not turns):
                raise ValueError(f"dòng {n}: R không có thủ đoạn, không mở đầu; C không có dấu +")
            tactics = [Tactic.INFO_REQUEST if x == SECRET else Tactic(x) for x in labels]
            turns.append(
                {
                    "speaker": "caller" if role == "C" else "receiver",
                    "text": content,
                    "tactics": list(dict.fromkeys(t.value for t in tactics)),
                    "risk": rule.update(tactics, SECRET in labels, bool(confirmed)),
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


def review_set(rows: list[dict], name: str) -> dict:
    """Trang duyệt: chỉ gồm val và test, có sẵn nhãn nháp để người duyệt nhận hoặc sửa."""
    rows = [r for r in rows if r["split"] != "train"]
    if not rows:
        raise ValueError("không có hội thoại val hay test để duyệt")
    data = blind_set(rows, f"{name}-duyet")
    for c, r in zip(data["conversations"], rows, strict=True):
        for shown, t in zip(c["turns"], r["turns"], strict=True):
            shown["draft"] = {"tactics": t["tactics"], "risk": t["risk"]}
    return data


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
    parser.add_argument("--review", action="store_true", help="tạo trang duyệt val và test")
    args = parser.parse_args()

    name = args.source.stem
    rows = parse_source(args.source.read_text(encoding="utf-8"), name)
    args.out.mkdir(parents=True, exist_ok=True)
    data = review_set(rows, name) if args.review else blind_set(rows, name)
    page = args.out / f"{data['set']}.html"
    page.write_text(render(data, TEMPLATE.read_text(encoding="utf-8")), encoding="utf-8")
    with (args.out / f"{name}-nhap.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)

    turns = [t for r in rows for t in r["turns"]]
    print(f"{len(rows)} hội thoại, {len(turns)} lượt; {len(data['conversations'])} trong {page}")
    for t in Tactic:
        print(f"  {t.value:<18} {sum(t.value in x['tactics'] for x in turns)}")
    for k in Risk:
        print(f"  mức {k.value}: {sum(x['risk'] == k for x in turns)}")


if __name__ == "__main__":
    main()

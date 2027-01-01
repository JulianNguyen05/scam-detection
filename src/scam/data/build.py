"""Ghép các đợt hội thoại tự soạn thành tập huấn luyện; val và test phải có người duyệt.

python -m scam.data.build annotation/pilot-v1.txt annotation/vi-dot-1.txt --review duyet.json

Thiếu bản duyệt thì chỉ tạo được bản nháp bằng --draft, tên tệp có đuôi -nhap. Bản AI rà soát
(<nguồn>.ra-soat-ai.json) được ghi là ai_reviewed và không thay cho người duyệt.
"""

import argparse
import hashlib
import json
import random
from pathlib import Path

from scam.data.annotation import parse_source, review_set
from scam.data.dataset import load_rows

# Số hội thoại công khai lấy cho mỗi ngôn ngữ và mỗi loại (lừa đảo, bình thường)
PUBLIC_COUNTS = {"train": 150, "val": 20, "test": 50}
MAX_TURNS = 60


def public_rows(rows: list[dict], seed: int = 42) -> list[dict]:
    """Chọn hội thoại công khai để mô hình không chỉ quen văn phong của bộ tự soạn.

    Dữ liệu này chỉ có nhãn cả cuộc. Cuộc bình thường được coi là nguy cơ 0 ở mọi lượt khi
    huấn luyện; mọi nhãn khác để trống và không tham gia loss. Cuộc gọi thật chỉ để kiểm tra.
    """
    rng = random.Random(seed)
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        if r["origin"] != "real":
            groups.setdefault((r["split"], r["lang"], r["is_scam"]), []).append(r)
    picked = []
    for split, count in PUBLIC_COUNTS.items():
        for lang in ("vi", "en"):
            for label in (0, 1):
                found = groups.get((split, lang, label), [])
                picked += [
                    r | {"origin": "public"} for r in rng.sample(found, min(count, len(found)))
                ]
    picked += [r | {"split": "test"} for r in rows if r["origin"] == "real"]
    out = []
    for r in picked:
        risk = 0 if r["split"] == "train" and not r["is_scam"] else None
        turns = [
            {"speaker": t.get("speaker", "unknown"), "text": t["text"]}
            | {"tactics": None, "risk": risk}
            for t in r["turns"]
            if t["text"].strip()
        ]
        out.append(r | {"label_source": "public", "turns": turns[:MAX_TURNS]})
    return out


def apply_review(rows: list[dict], name: str, review: dict) -> tuple[int, int]:
    """Thay nhãn nháp bằng nhãn người duyệt. Trả về (số lượt đã duyệt, số lượt bị sửa)."""
    expected = review_set(rows, name)
    if (review["set"], review["hash"]) != (expected["set"], expected["hash"]):
        raise ValueError(f"tệp duyệt không khớp phiên bản hiện tại của {name}")
    done = {c["id"]: c["turns"] for c in review["conversations"]}
    total = changed = 0
    for r in rows:
        if r["split"] == "train":
            continue
        answers = done.get(r["id"]) or [None]
        if any(a is None or a["unsure"] for a in answers):
            raise ValueError(f"{r['id']}: còn lượt chưa duyệt hoặc không chắc")
        for turn, a in zip(r["turns"], answers, strict=True):
            total += 1
            changed += set(a["tactics"]) != set(turn["tactics"]) or a["risk"] != turn["risk"]
            turn["tactics"], turn["risk"] = a["tactics"], a["risk"]
        r["label_source"] = "human_reviewed"
    return total, changed


def review_digest(rows: list[dict], name: str) -> str:
    """Mã băm cả lời nói lẫn nhãn của val và test; sửa một nhãn là mã đổi."""
    payload = json.dumps(review_set(rows, name), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


def mark_ai_review(rows: list[dict], name: str, record: dict) -> None:
    """Ghi nhận val và test đã được AI rà soát, nếu nhãn chưa bị sửa từ lần rà soát đó."""
    if record["digest"] != review_digest(rows, name):
        raise ValueError(f"{name}: val/test đã đổi sau lần AI rà soát, cần rà soát lại")
    for r in rows:
        if r["split"] != "train":
            r["label_source"] = "ai_reviewed"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sources", type=Path, nargs="+")
    parser.add_argument(
        "--review", type=Path, nargs="*", default=[], help="tệp JSON từ trang duyệt"
    )
    parser.add_argument(
        "--draft", action="store_true", help="chấp nhận val/test chưa có người duyệt"
    )
    parser.add_argument(
        "--public", type=Path, help="trộn thêm hội thoại từ tệp của scam.data.public"
    )
    parser.add_argument("--out", type=Path, default=Path("data/processed/vi-v3.jsonl"))
    args = parser.parse_args()

    reviews = {}
    for path in args.review:
        review = json.loads(path.read_text(encoding="utf-8"))
        reviews[review["set"]] = review
    rows = []
    for source in args.sources:
        name = source.stem
        part = parse_source(source.read_text(encoding="utf-8"), name)
        if review := reviews.pop(f"{name}-duyet", None):
            total, changed = apply_review(part, name, review)
            print(f"{name}: người duyệt {total} lượt, sửa {changed}")
        elif (record := source.with_suffix(".ra-soat-ai.json")).exists():
            mark_ai_review(part, name, json.loads(record.read_text(encoding="utf-8")))
        rows += part
    if reviews:
        parser.error(f"tệp duyệt không thuộc nguồn nào: {', '.join(reviews)}")

    pending = sum(r["split"] != "train" and r["label_source"] != "human_reviewed" for r in rows)
    if pending and not args.draft:
        parser.error(
            f"{pending} hội thoại val/test chưa có người duyệt; dùng --review hoặc --draft"
        )
    if args.public:
        extra = public_rows(load_rows(args.public))
        print(f"thêm {len(extra)} hội thoại công khai, chỉ có nhãn cả cuộc")
        rows += extra
    out = args.out.with_stem(args.out.stem + "-nhap") if pending else args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"{len(rows)} hội thoại, {pending} hội thoại val/test chưa có người duyệt -> {out}")


if __name__ == "__main__":
    main()

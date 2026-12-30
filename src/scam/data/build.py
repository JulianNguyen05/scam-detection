"""Ghép các đợt hội thoại tự soạn thành tập huấn luyện; val và test phải có người duyệt.

python -m scam.data.build annotation/pilot-v1.txt annotation/vi-dot-1.txt --review duyet.json

Thiếu bản duyệt thì chỉ tạo được bản nháp bằng --draft, tên tệp có đuôi -nhap.
"""

import argparse
import json
from pathlib import Path

from scam.data.annotation import parse_source, review_set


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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sources", type=Path, nargs="+")
    parser.add_argument(
        "--review", type=Path, nargs="*", default=[], help="tệp JSON từ trang duyệt"
    )
    parser.add_argument(
        "--draft", action="store_true", help="chấp nhận val/test chưa có người duyệt"
    )
    parser.add_argument("--out", type=Path, default=Path("data/processed/vi-v1.jsonl"))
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
        rows += part
    if reviews:
        parser.error(f"tệp duyệt không thuộc nguồn nào: {', '.join(reviews)}")

    pending = sum(r["split"] != "train" and r["label_source"] == "ai_draft" for r in rows)
    if pending and not args.draft:
        parser.error(
            f"{pending} hội thoại val/test chưa có người duyệt; dùng --review hoặc --draft"
        )
    out = args.out.with_stem(args.out.stem + "-nhap") if pending else args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"{len(rows)} hội thoại, {pending} hội thoại val/test chưa duyệt -> {out}")


if __name__ == "__main__":
    main()

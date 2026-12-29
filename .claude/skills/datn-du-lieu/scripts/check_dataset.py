"""Kiểm tra tập hội thoại JSONL: lược đồ, rò rỉ giữa các tập, nguồn một lớp."""

import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict

SPLITS = {"train", "val", "test"}
SPEAKERS = {"caller", "receiver", "unknown"}
TACTICS = {
    "gia_danh",
    "de_doa",
    "khan_cap",
    "du_loi",
    "yeu_cau_thong_tin",
    "yeu_cau_tien",
    "cai_ung_dung",
    "co_lap",
}


def normalize(turns):
    text = " ".join(t["text"] for t in turns)
    text = unicodedata.normalize("NFC", text).lower()
    return " ".join(re.findall(r"\w+", text))


def row_errors(r):
    if not isinstance(r, dict):
        return ["dòng không phải object"]
    errs = [f"thiếu {k}" for k in ("id", "group_id", "source", "origin") if not r.get(k)]
    if r.get("lang") not in ("vi", "en"):
        errs.append("lang phải là vi/en")
    if r.get("is_scam") not in (0, 1):
        errs.append("is_scam phải là 0/1")
    if r.get("split") not in SPLITS:
        errs.append("split phải là train/val/test")
    turns = r.get("turns")
    if not isinstance(turns, list) or not turns:
        return errs + ["turns rỗng hoặc sai kiểu"]
    for i, t in enumerate(turns):
        if not isinstance(t, dict):
            errs.append(f"lượt {i}: không phải object")
            continue
        text = t.get("text")
        if not isinstance(text, str) or not text.strip():
            errs.append(f"lượt {i}: text rỗng")
        elif text != unicodedata.normalize("NFC", text):
            errs.append(f"lượt {i}: chưa chuẩn hoá NFC")
        if t.get("speaker") not in SPEAKERS:
            errs.append(f"lượt {i}: speaker phải là caller/receiver/unknown")
        if t.get("risk", -1) not in (None, 0, 1, 2, 3):
            errs.append(f"lượt {i}: risk phải là 0..3, hoặc null nếu chưa gán nhãn")
        tactics = t.get("tactics", "")
        if tactics is None:
            continue  # chưa gán nhãn
        if not isinstance(tactics, list):
            errs.append(f"lượt {i}: tactics phải là danh sách, hoặc null nếu chưa gán nhãn")
        elif set(map(str, tactics)) - TACTICS:
            errs.append(f"lượt {i}: thủ đoạn lạ {sorted(set(map(str, tactics)) - TACTICS)}")
    return errs


def check(path):
    errors, warnings, rows = [], [], []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append(f"dòng {n}: JSON hỏng ({e.msg})")
                continue
            errs = row_errors(r)
            errors += [f"dòng {n}: {e}" for e in errs]
            if not errs:
                rows.append(r)
    if not rows:
        errors.append("không có dòng hợp lệ nào")

    ids = Counter(r["id"] for r in rows)
    errors += [f"id trùng: {i}" for i, c in ids.items() if c > 1]

    groups, texts, sources = defaultdict(set), defaultdict(list), defaultdict(set)
    for r in rows:
        groups[r["group_id"]].add(r["split"])
        texts[normalize(r["turns"])].append(r)
        sources[(r["lang"], r["source"])].add(r["is_scam"])
    errors += [f"rò rỉ: nhóm {g} nằm ở {sorted(s)}" for g, s in groups.items() if len(s) > 1]
    for same in texts.values():
        names = [r["id"] for r in same]
        if len({r["split"] for r in same}) > 1:
            errors.append(f"rò rỉ: nội dung trùng giữa các tập: {names}")
        elif len(same) > 1:
            warnings.append(f"nội dung trùng: {names}")
        if len({r["is_scam"] for r in same}) > 1:
            errors.append(f"cùng nội dung nhưng khác nhãn: {names}")
    warnings += [
        f"nguồn {s} ({lang}) chỉ có lớp {c}: mô hình có thể học nguồn"
        for (lang, s), c in sources.items()
        if len(c) == 1
    ]
    return rows, errors, warnings


def main():
    if len(sys.argv) != 2:
        sys.exit("Cách dùng: python check_dataset.py <tệp.jsonl>")
    sys.stdout.reconfigure(encoding="utf-8")
    rows, errors, warnings = check(sys.argv[1])
    print("split  lang  is_scam  số hội thoại")
    for k, c in sorted(Counter((r["split"], r["lang"], r["is_scam"]) for r in rows).items()):
        print(f"{k[0]:<6} {k[1]:<5} {k[2]:<8} {c}")
    for title, items in (("CẢNH BÁO", warnings), ("LỖI", errors)):
        print(f"\n{title}: {len(items)}")
        for x in items[:50]:
            print(" -", x)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

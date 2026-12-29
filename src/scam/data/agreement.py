"""So hai tệp gán nhãn: Cohen's kappa từng thủ đoạn, kappa trọng số bậc hai cho mức nguy cơ.

python -m scam.data.agreement A.json B.json
"""

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

from scam.data.annotation import OUT_DIR, TACTIC_GUIDE

THRESHOLD = 0.6  # đã duyệt trong docs/Huong_dan_gan_nhan.docx
MIN_POSITIVES = 10  # ít hơn thì kappa dao động mạnh, chỉ nên đọc kèm số lần xuất hiện
RISK_LEVELS = 4


def kappa(pairs: list[tuple[int, int]], levels: int = 2) -> float | None:
    """Trọng số bậc hai; với 2 mức thì trùng với Cohen's kappa thường. None nếu không xác định."""
    n = len(pairs)
    a, b = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    observed = sum((x - y) ** 2 for x, y in pairs) * n
    expected = sum((i - j) ** 2 * a[i] * b[j] for i in range(levels) for j in range(levels))
    return 1 - observed / expected if expected else None


def interval(groups: list[list[tuple[int, int]]], levels: int, rounds: int = 1000):
    """Khoảng tin cậy 95%: lấy mẫu lại cả hội thoại, vì các lượt trong đó không độc lập."""
    rng = random.Random(0)
    values = []
    for _ in range(rounds):
        sample = rng.choices(groups, k=len(groups))
        value = kappa([p for g in sample for p in g], levels)
        if value is not None:
            values.append(value)
    if len(values) < rounds * 0.9:
        return None
    values.sort()
    return values[int(len(values) * 0.025)], values[int(len(values) * 0.975)]


def pair_turns(a: dict, b: dict, conversations: list[dict]) -> tuple[list[dict], dict]:
    """Ghép các lượt cả hai đã gán; lượt "không chắc" không tính kappa nhưng vẫn phải thảo luận."""
    if a["hash"] != b["hash"]:
        raise ValueError("hai tệp thuộc hai phiên bản dữ liệu khác nhau")
    if a["annotator"].casefold() == b["annotator"].casefold():
        raise ValueError("hai tệp cùng tên người gán")
    left, right = ({c["id"]: c["turns"] for c in x["conversations"]} for x in (a, b))
    pairs, skipped = [], {"missing": 0, "unsure": 0}
    for c in conversations:
        nothing = [None] * len(c["turns"])
        x_turns, y_turns = left.get(c["id"], nothing), right.get(c["id"], nothing)
        for i, (turn, x, y) in enumerate(zip(c["turns"], x_turns, y_turns, strict=True)):
            if x is None or y is None:
                skipped["missing"] += 1
                continue
            unsure = x["unsure"] or y["unsure"]
            skipped["unsure"] += unsure
            pairs.append({"id": c["id"], "turn": i, **turn, "a": x, "b": y, "unsure": unsure})
    return pairs, skipped


def measure(pairs: list[dict]) -> list[dict]:
    def row(name, items, value, levels):
        groups: dict[str, list[tuple[int, int]]] = {}
        for p in items:
            groups.setdefault(p["id"], []).append((value(p["a"]), value(p["b"])))
        flat = [p for g in groups.values() for p in g]
        return {
            "name": name,
            "n": len(flat),
            "a": sum(x > 0 for x, _ in flat),
            "b": sum(y > 0 for _, y in flat),
            "agree": sum(x == y for x, y in flat) / len(flat),
            "kappa": kappa(flat, levels),
            "ci": interval(list(groups.values()), levels),
        }

    sure = [p for p in pairs if not p["unsure"]]
    caller = [p for p in sure if p["speaker"] == "caller"]
    if not caller:
        raise ValueError("chưa có lượt nào được cả hai người gán")
    rows = [
        row(title, caller, lambda x, t=tactic: int(t in x["tactics"]), 2)
        for tactic, title, *_ in TACTIC_GUIDE
    ]
    # Lượt người nghe thường chỉ giữ mức cũ, tính vào sẽ làm kappa cao giả
    rows.append(row("Mức nguy cơ (lượt người gọi)", caller, lambda x: x["risk"], RISK_LEVELS))
    rows.append(row("Mức nguy cơ (mọi lượt)", sure, lambda x: x["risk"], RISK_LEVELS))
    return rows


def verdict(r: dict) -> str:
    if r["kappa"] is None:
        return "không tính được"
    few = max(r["a"], r["b"]) < MIN_POSITIVES
    return ("đạt" if r["kappa"] >= THRESHOLD else "CHƯA ĐẠT") + (", ít mẫu" if few else "")


def report(rows: list[dict], skipped: dict, names: tuple[str, str]) -> str:
    lines = [
        f"# Độ đồng thuận: {names[0]} và {names[1]}",
        "",
        f"Ngưỡng kappa: {THRESHOLD}. Lượt thiếu nhãn: {skipped['missing']}. "
        f"Lượt có người không chắc: {skipped['unsure']}.",
        "",
        f"| Nhãn | Số lượt | {names[0]} gán | {names[1]} gán "
        "| Trùng khớp | Kappa | KTC 95% | Kết luận |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        k = "-" if r["kappa"] is None else f"{r['kappa']:.2f}"
        ci = "-" if r["ci"] is None else f"{r['ci'][0]:.2f} đến {r['ci'][1]:.2f}"
        lines.append(
            f"| {r['name']} | {r['n']} | {r['a']} | {r['b']} | {r['agree']:.0%} | {k} | {ci} "
            f"| {verdict(r)} |"
        )
    lines += ["", "Với mức nguy cơ, hai cột “gán” đếm số lượt từ mức 1 trở lên."]
    return "\n".join(lines) + "\n"


def disagreements(pairs: list[dict]) -> list[dict]:
    titles = {t.value: title for t, title, *_ in TACTIC_GUIDE}

    def show(x):
        return "không chắc" if x["unsure"] else ", ".join(titles[t] for t in x["tactics"])

    return [
        {
            "hội thoại": p["id"],
            "lượt": p["turn"] + 1,
            "người nói": "người gọi" if p["speaker"] == "caller" else "người nghe",
            "lời nói": p["text"],
            "thủ đoạn A": show(p["a"]),
            "thủ đoạn B": show(p["b"]),
            "mức A": p["a"]["risk"],
            "mức B": p["b"]["risk"],
            "ghi chú A": p["a"]["note"],
            "ghi chú B": p["b"]["note"],
            "thống nhất": "",
        }
        for p in pairs
        if p["unsure"]
        or p["a"]["risk"] != p["b"]["risk"]
        or set(p["a"]["tactics"]) != set(p["b"]["tactics"])
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    parser.add_argument("--data", type=Path, default=OUT_DIR / "pilot-v1-nhap.jsonl")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    from scam.data.annotation import blind_set
    from scam.data.dataset import load_rows

    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (args.a, args.b))
    data = blind_set(load_rows(args.data), a["set"])
    if data["hash"] != a["hash"]:
        parser.error("tệp gán nhãn không khớp --data; hội thoại đã bị sửa sau khi gán?")
    pairs, skipped = pair_turns(a, b, data["conversations"])
    text = report(measure(pairs), skipped, (a["annotator"], b["annotator"]))
    diff = disagreements(pairs)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "dong-thuan.md").write_text(text, encoding="utf-8")
    if diff:
        # utf-8-sig để Excel hiện đúng tiếng Việt
        with (args.out / "cho-lech.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, diff[0].keys())
            writer.writeheader()
            writer.writerows(diff)
    print(text)
    print(f"{len(diff)} lượt cần thảo luận" + (f": {args.out / 'cho-lech.csv'}" if diff else ""))


if __name__ == "__main__":
    main()

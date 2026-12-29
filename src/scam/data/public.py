"""Tải các bộ dữ liệu công khai, khử trùng, ghép bản dịch và chia tập theo nhóm.

Bộ tiếng Việt là bản dịch máy của phần train ba bộ tiếng Anh, còn các bộ tiếng Anh lại
trùng nhau nhiều. Vì vậy không dùng cách chia có sẵn: mọi bản dịch và bản gần trùng của
một hội thoại được gom vào cùng group_id rồi mới chia tập.

    python -m scam.data.public --raw data/raw --out data/processed/public-v0.jsonl
"""

import argparse
import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from huggingface_hub import hf_hub_download
from scipy.optimize import linear_sum_assignment
from sklearn.feature_extraction.text import TfidfVectorizer

from scam.data.dataset import file_hash
from scam.text import normalize

NEAR_DUPLICATE = 0.5  # cosine TF-IDF; đặt thấp có chủ ý để thà gom thừa còn hơn rò rỉ
SPLIT_RATIO = {"train": 0.8, "val": 0.1, "test": 0.1}
# Kịch bản giấu khỏi train/val để đo khả năng nhận ra kiểu lừa đảo chưa từng thấy.
UNSEEN = frozenset({"support", "reward", "insurance", "delivery"})


@dataclass(frozen=True)
class Source:
    name: str
    repo: str
    revision: str
    files: tuple[str, ...]
    lang: str
    origin: str


SOURCES = (
    Source(
        "single-turn-en",
        "BothBosu/scam-dialogue",
        "321b961b5ae353e19ed479b960658dcd223d5e06",
        ("scam-dialogue_train.csv", "scam-dialogue_test.csv"),
        "en",
        "synthetic",
    ),
    Source(
        "single-agent-en",
        "BothBosu/single-agent-scam-conversations",
        "1debe2743472927cd4ed3bf39e8b0d8234bd5e3f",
        ("single-agent-scam-dialogue_train.csv", "single-agent-scam-dialogue_test.csv"),
        "en",
        "synthetic",
    ),
    Source(
        "multi-agent-en",
        "BothBosu/multi-agent-scam-conversation",
        "709db2b6c37f424c3070f29138abb33971e21ab9",
        ("agent_conversation_train.csv", "agent_conversation_test.csv"),
        "en",
        "synthetic",
    ),
    Source(
        "translated-vi",
        "adamtc/scam_dialogues",
        "123b204a85b280439da8c1901b0703cec0fe3b0b",
        ("scam-dialogues-train-text.json",),
        "vi",
        "translated",
    ),
    Source(
        "youtube-en",
        "BothBosu/youtube-scam-conversations",
        "d0b94f1e2a9522af4703154c805d02d5c596110d",
        ("youtube_scam_conversations.csv",),
        "en",
        "real",
    ),
)

SCENARIO_VI = {
    "hỗ trợ kỹ thuật": "support",
    "sai số": "wrong",  # dịch máy của "wrong number"
    "vận chuyển": "delivery",
    "bảo hiểm": "insurance",
    "đền bù": "refund",
    "phần thưởng": "reward",
    "số an sinh xã hội": "ssn",
    "cuộc hẹn": "appointment",
    "tiếp thị qua điện thoại": "telemarketing",
}
# Đổi mọi vai về caller/receiver: "Suspect" và "Innocent" làm lộ nhãn.
ROLES = {
    "caller": "caller",
    "suspect": "caller",
    "b": "caller",
    "receiver": "receiver",
    "innocent": "receiver",
    "a": "receiver",
}
ROLE_PATTERN = re.compile(
    r"(?:^|(?<=[\s.?!…,\"”*]))(caller|receiver|Suspect|Innocent|A|B)\s*:", re.MULTILINE
)


def parse_turns(dialogue: str) -> list[dict]:
    """Tách hội thoại thành lượt nói, gộp các lượt liền nhau của cùng một người."""
    parts = ROLE_PATTERN.split(dialogue)
    pairs = [("unknown", parts[0])]
    pairs += [(ROLES[r.lower()], t) for r, t in zip(parts[1::2], parts[2::2], strict=True)]
    turns: list[dict] = []
    for speaker, raw in pairs:
        text = normalize(raw)
        if not re.search(r"\w", text):
            continue
        if turns and turns[-1]["speaker"] == speaker:
            turns[-1]["text"] += " " + text
        else:
            turns.append({"speaker": speaker, "text": text, "tactics": None, "risk": None})
    return turns


def full_text(row: dict) -> str:
    return " ".join(t["text"] for t in row["turns"])


def load_source(source: Source, raw_dir: Path) -> list[dict]:
    rows = []
    for name in source.files:
        path = Path(
            hf_hub_download(
                source.repo,
                name,
                repo_type="dataset",
                revision=source.revision,
                local_dir=raw_dir / source.name,
            )
        )
        with path.open(encoding="utf-8-sig", newline="") as f:
            records = json.load(f) if path.suffix == ".json" else list(csv.DictReader(f))
        for i, record in enumerate(records):
            label = record["labels"] if "labels" in record else record["label"]
            rows.append(
                {
                    "id": f"{source.name}-{path.stem.rsplit('_', 1)[-1]}-{i:04d}",
                    "group_id": "",
                    "lang": source.lang,
                    "channel": "call",
                    "source": source.name,
                    "origin": source.origin,
                    "scenario": SCENARIO_VI.get(record["type"], record["type"]),
                    "is_scam": int(label),
                    "split": "",
                    "turns": parse_turns(record["dialogue"]),
                }
            )
    return rows


def deduplicate(rows: list[dict]) -> list[dict]:
    """Bỏ hội thoại trùng nội dung (không xét hoa thường, dấu câu)."""
    seen: dict[str, dict] = {}
    for row in rows:
        key = " ".join(re.findall(r"\w+", full_text(row).lower()))
        if key in seen and seen[key]["is_scam"] != row["is_scam"]:
            raise ValueError(f"Cùng nội dung nhưng khác nhãn: {seen[key]['id']}, {row['id']}")
        seen.setdefault(key, row)
    return list(seen.values())


def near_duplicates(texts: list[str], threshold: float) -> list[tuple[int, int]]:
    if len(texts) < 2:
        return []
    x = TfidfVectorizer(ngram_range=(1, 3), sublinear_tf=True).fit_transform(texts)
    sim = (x @ x.T).tocoo()
    keep = (sim.data > threshold) & (sim.row < sim.col)
    return list(zip(sim.row[keep].tolist(), sim.col[keep].tolist(), strict=True))


def _anchors(text: str) -> list[str]:
    """Con số và từ không dấu: phần thường giữ nguyên sau khi dịch."""
    numbers = [re.sub(r"\D", "", n) for n in re.findall(r"\d[\d,.\-:]*", text)]
    return numbers + [w.lower() for w in re.findall(r"\b[A-Za-z]{3,}\b", text)]


def match_translations(vi: list[dict], en: list[dict]) -> list[tuple[int, int]]:
    """Ghép mỗi bản dịch với bản gốc có khả năng nhất, tối đa một-một.

    Dùng tên riêng và con số chung, chênh lệch số lượt nói và độ dài tương đối.
    """
    if not vi or not en:
        return []
    a, b = ([_anchors(full_text(r)) for r in rows] for rows in (vi, en))
    shared = {t for x in a for t in x} & {t for x in b for t in x}
    if shared:
        vec = TfidfVectorizer(analyzer=lambda ts: [t for t in ts if t in shared], sublinear_tf=True)
        xb = vec.fit_transform(b)
        score = (vec.transform(a) @ xb.T).toarray()
    else:
        score = np.zeros((len(vi), len(en)))
    turns_a, turns_b = (np.array([len(r["turns"]) for r in rows]) for rows in (vi, en))
    len_a, len_b = (np.log([len(full_text(r)) + 1 for r in rows]) for rows in (vi, en))
    len_a, len_b = len_a - np.median(len_a), len_b - np.median(len_b)
    score -= 0.03 * np.minimum(np.abs(turns_a[:, None] - turns_b), 10)
    score -= 0.5 * np.minimum(np.abs(len_a[:, None] - len_b), 1)
    # Bản gốc có thể đã bị khử trùng nên lấy thêm lựa chọn tốt nhất không ràng buộc.
    rows_i, cols_i = linear_sum_assignment(-score)
    pairs = set(zip(rows_i.tolist(), cols_i.tolist(), strict=True))
    pairs |= set(enumerate(score.argmax(axis=1).tolist()))
    return sorted(pairs)


def assign_groups(rows: list[dict]) -> None:
    parent = list(range(len(rows)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        a, b = find(i), find(j)
        parent[max(a, b)] = min(a, b)

    by_lang: dict[str, list[int]] = defaultdict(list)
    by_scenario: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        by_lang[row["lang"]].append(i)
        by_scenario[row["scenario"], row["lang"]].append(i)

    for idx in by_lang.values():
        for a, b in near_duplicates([full_text(rows[i]) for i in idx], NEAR_DUPLICATE):
            union(idx[a], idx[b])
    for scenario in sorted({r["scenario"] for r in rows}):
        vi, en = by_scenario[scenario, "vi"], by_scenario[scenario, "en"]
        for a, b in match_translations([rows[i] for i in vi], [rows[i] for i in en]):
            union(vi[a], en[b])
    for i, row in enumerate(rows):
        digest = hashlib.sha1(rows[find(i)]["id"].encode()).hexdigest()[:10]
        row["group_id"] = f"pub-{digest}"


def assign_splits(rows: list[dict], seed: int) -> None:
    """Chia nguyên nhóm vào train/val/test, giữ tỷ lệ theo từng kịch bản và ngôn ngữ."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["group_id"]].append(row)
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    keys.sort(key=lambda k: -len(groups[k]))  # nhóm lớn xếp trước, sort ổn định
    total = Counter((r["scenario"], r["lang"]) for r in rows)
    used: Counter = Counter()

    def fill(split: str, members: list[dict]) -> float:
        strata = {(r["scenario"], r["lang"]) for r in members}
        return max(used[split, *s] / (SPLIT_RATIO[split] * total[s]) for s in strata)

    for key in keys:
        members = groups[key]
        split = min(SPLIT_RATIO, key=lambda s: fill(s, members)) if len(members) < 10 else "train"
        for row in members:
            row["split"] = split
            used[split, row["scenario"], row["lang"]] += 1


def hold_out(rows: list[dict], scenarios: frozenset[str]) -> list[dict]:
    """Bản chia thứ hai: test chỉ gồm các kịch bản bị giấu, phần còn lại để huấn luyện."""
    hidden = {r["group_id"] for r in rows if r["scenario"] in scenarios}
    out = []
    for row in rows:
        if row["origin"] == "real" or row["scenario"] in scenarios:
            out.append(row | {"split": "test"})
        elif row["group_id"] not in hidden:  # bỏ bản gần trùng với kịch bản bị giấu
            out.append(row | {"split": "val" if row["split"] == "val" else "train"})
    return out


def write_jsonl(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    counts = dict(Counter(r["split"] for r in rows))
    print(f"Đã ghi {path} {counts}, sha256 {file_hash(path)}")


def build(raw_dir: Path, out: Path, seed: int) -> list[dict]:
    synthetic, real = [], []
    for source in SOURCES:
        (real if source.origin == "real" else synthetic).extend(load_source(source, raw_dir))
    print(f"Đã tải {len(synthetic)} hội thoại tổng hợp/dịch và {len(real)} hội thoại YouTube")
    rows = deduplicate([r for r in synthetic if r["turns"]])
    print(f"Còn {len(rows)} sau khi bỏ trùng nội dung")
    assign_groups(rows)
    assign_splits(rows, seed)
    for row in real:  # chỉ để kiểm tra ngoài miền, không bao giờ dùng để huấn luyện
        row["group_id"], row["split"] = row["id"], "test"
    rows += real

    sizes = Counter(r["group_id"] for r in rows)
    print(f"{len(sizes)} nhóm, nhóm lớn nhất {max(sizes.values())} hội thoại")
    write_jsonl(rows, out)
    write_jsonl(hold_out(rows, UNSEEN), out.with_name(f"{out.stem}-unseen.jsonl"))
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--raw", type=Path, default=Path("data/raw"))
    p.add_argument("--out", type=Path, default=Path("data/processed/public-v0.jsonl"))
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    build(args.raw, args.out, args.seed)


if __name__ == "__main__":
    main()

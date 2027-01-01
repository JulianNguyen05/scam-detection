import json
import random
import re
from pathlib import Path

import pytest

from scam.data.agreement import disagreements, kappa, measure, pair_turns
from scam.data.annotation import TACTIC_GUIDE, blind_set, parse_source, render, review_set
from scam.data.build import apply_review, mark_ai_review, public_rows, review_digest
from scam.data.build import main as build_main
from scam.schema import Tactic

SOURCE = """
## cong_an vneid test
# scam call
C gia_danh | Tôi là công an.
R | Dạ.
C yeu_cau_tien khan_cap | Chuyển tiền ngay.
## shipper train
# normal message
C yeu_cau_tien | Đơn 95 nghìn ạ.
R+ | Đúng đơn của anh.
"""


def label(risk, *tactics, unsure=False):
    return {
        "tactics": None if unsure else list(tactics),
        "risk": risk,
        "unsure": unsure,
        "note": "",
    }


def answers(data, name, **changes):
    turns = {c["id"]: [label(1, "gia_danh") for _ in c["turns"]] for c in data["conversations"]}
    for key, value in changes.items():
        turns[data["conversations"][0]["id"]][int(key[1:])] = value
    rows = [{"id": k, "turns": v} for k, v in turns.items()]
    return {"hash": data["hash"], "annotator": name, "conversations": rows}


def test_receiver_carries_risk_forward():
    rows = {r["scenario"]: r for r in parse_source(SOURCE, "t")}
    assert [t["risk"] for t in rows["cong_an"]["turns"]] == [0, 0, 3]
    assert [t["risk"] for t in rows["shipper"]["turns"]] == [1, 0]


@pytest.mark.parametrize(
    "bad", ["C+ | sai dấu", "R de_doa | sai vai", "C bia_dat | nhãn lạ", "## x train", "lạc dòng"]
)
def test_bad_source_is_rejected(bad):
    with pytest.raises(ValueError):
        parse_source(f"## x train\n# scam call\nC | mở đầu\n{bad}", "t")


def test_annotators_never_see_answers():
    html = render(blind_set(parse_source(SOURCE, "t"), "t"), "__DATA__")
    assert "Tôi là công an" in html
    for leak in ("is_scam", "scenario", "shipper", "risk", "ai_draft"):
        assert leak not in html


def test_text_cannot_close_the_script_tag():
    rows = parse_source("## x train\n# scam call\nC | </script><b>", "t")
    assert "</script>" not in render(blind_set(rows, "t"), "__DATA__")


def test_guide_covers_every_tactic():
    assert {t for t, *_ in TACTIC_GUIDE} == set(Tactic)


def test_pilot_is_balanced_within_each_scenario():
    source = Path(__file__).parents[1] / "annotation/pilot-v1.txt"
    rows = parse_source(source.read_text(encoding="utf-8"), "pilot-v1")
    assert len(rows) == 50 and sum(r["is_scam"] for r in rows) == 25
    classes = {}
    for r in rows:
        classes.setdefault(r["scenario"], set()).add(r["is_scam"])
    assert all(c == {0, 1} for c in classes.values())


@pytest.mark.parametrize("levels", [2, 4])
def test_kappa_matches_sklearn(levels):
    metrics = pytest.importorskip("sklearn.metrics")
    rng = random.Random(levels)
    pairs = [
        (x := rng.randrange(levels), rng.choice([x, rng.randrange(levels)])) for _ in range(90)
    ]
    expected = metrics.cohen_kappa_score(*zip(*pairs, strict=True), weights="quadratic")
    assert kappa(pairs, levels) == pytest.approx(expected)


def test_kappa_undefined_when_label_never_used():
    assert kappa([(0, 0)] * 5) is None


def test_unsure_turns_are_discussed_but_not_scored():
    data = blind_set(parse_source(SOURCE, "t"), "t")
    a, b = answers(data, "A"), answers(data, "B", t0=label(None, unsure=True))
    pairs, skipped = pair_turns(a, b, data["conversations"])
    assert skipped == {"missing": 0, "unsure": 1}
    assert len(disagreements(pairs)) == 1
    assert measure(pairs)[-1]["n"] == len(pairs) - 1


def test_partial_file_counts_as_missing():
    data = blind_set(parse_source(SOURCE, "t"), "t")
    a, b = answers(data, "A"), answers(data, "B")
    dropped = b["conversations"].pop()
    _, skipped = pair_turns(a, b, data["conversations"])
    assert skipped["missing"] == len(dropped["turns"])


def test_mismatched_files_are_rejected():
    data = blind_set(parse_source(SOURCE, "t"), "t")
    a = answers(data, "A")
    for other in (answers(data, "a"), answers(data, "B") | {"hash": "khác"}):
        with pytest.raises(ValueError):
            pair_turns(a, other, data["conversations"])


def risks(body):
    return [t["risk"] for t in parse_source(f"## x train\n# scam call\n{body}", "t")[0]["turns"]]


@pytest.mark.parametrize(
    "body, expected",
    [
        ("C gia_danh | a\nR | b\nC khan_cap | c\nR | d\nC yeu_cau_tien | e", [0, 0, 2, 2, 3]),
        ("C gia_danh | a\nR | b\nC otp | c", [0, 0, 3]),
        ("C yeu_cau_thong_tin | a\nR | b\nC gia_danh | c", [1, 1, 1]),
        # Đã xác nhận thì yêu cầu trả tiền không còn đáng ngờ, nhưng thúc ép vẫn làm tăng mức
        ("C yeu_cau_tien | a\nR+ | b\nC yeu_cau_tien | c", [1, 0, 0]),
        ("C yeu_cau_tien | a\nR+ | b\nC khan_cap | c", [1, 0, 3]),
        # Xác nhận không hạ được mức 2, 3 hay dấu hiệu áp lực
        ("C khan_cap | a\nR+ | b", [1, 1]),
        ("C khan_cap yeu_cau_tien | a\nR+ | b", [3, 3]),
    ],
)
def test_risk_follows_the_four_questions(body, expected):
    assert risks(body) == expected


@pytest.mark.parametrize("batch", ["vi-dot-1", "vi-dot-2"])
def test_batches_keep_situations_balanced_and_in_one_split(batch):
    source = Path(__file__).parents[1] / f"annotation/{batch}.txt"
    rows = parse_source(source.read_text(encoding="utf-8"), batch)
    groups = {}
    for r in rows:
        groups.setdefault(r["group_id"], []).append((r["split"], r["is_scam"]))
        speakers = [t["speaker"] for t in r["turns"]]
        assert all(a != b for a, b in zip(speakers, speakers[1:], strict=False)), r["id"]
    assert len(rows) == 200
    for items in groups.values():
        assert sorted(s for _, s in items) == [0, 0, 1, 1] and len({x for x, _ in items}) == 1


def test_card_number_and_otp_in_one_turn_count_once():
    rows = parse_source("## x train\n# scam call\nC yeu_cau_thong_tin otp | a", "t")
    assert rows[0]["turns"][0] == {
        "speaker": "caller",
        "text": "a",
        "tactics": ["yeu_cau_thong_tin"],
        "risk": 3,
    }


def reviewed(rows, **changes):
    data = review_set(rows, "t")
    turns = {c["id"]: [label(0) | t["draft"] for t in c["turns"]] for c in data["conversations"]}
    next(iter(turns.values()))[0] |= changes
    rows = [{"id": k, "turns": v} for k, v in turns.items()]
    return {"set": data["set"], "hash": data["hash"], "conversations": rows}


def test_review_replaces_drafts_only_in_val_and_test():
    rows = parse_source(SOURCE, "t")
    assert len(review_set(rows, "t")["conversations"]) == 1
    assert apply_review(rows, "t", reviewed(rows, risk=2)) == (3, 1)
    by_split = {r["split"]: r for r in rows}
    assert by_split["test"]["turns"][0]["risk"] == 2
    assert by_split["test"]["label_source"] == "human_reviewed"
    assert by_split["train"]["label_source"] == "ai_draft"


def test_ai_review_is_recorded_apart_from_human_review():
    rows = parse_source(SOURCE, "t")
    record = {"digest": review_digest(rows, "t")}
    mark_ai_review(rows, "t", record)
    assert {r["split"]: r["label_source"] for r in rows} == {
        "train": "ai_draft",
        "test": "ai_reviewed",
    }
    next(r for r in rows if r["split"] == "test")["turns"][0]["tactics"] = ["de_doa"]
    with pytest.raises(ValueError, match="rà soát lại"):
        mark_ai_review(rows, "t", record)


def test_ai_review_does_not_unlock_the_final_file(tmp_path, monkeypatch):
    source = tmp_path / "t.txt"
    source.write_text(SOURCE, encoding="utf-8")
    record = {"digest": review_digest(parse_source(SOURCE, "t"), "t")}
    source.with_suffix(".ra-soat-ai.json").write_text(json.dumps(record), encoding="utf-8")
    argv = ["build", str(source), "--out", str(tmp_path / "vi.jsonl")]
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(SystemExit):
        build_main()
    monkeypatch.setattr("sys.argv", [*argv, "--draft"])
    build_main()
    assert not (tmp_path / "vi.jsonl").exists()
    assert "ai_reviewed" in (tmp_path / "vi-nhap.jsonl").read_text(encoding="utf-8")


@pytest.mark.parametrize("batch", ["vi-dot-1", "vi-dot-2"])
def test_every_val_and_test_situation_has_a_source(batch):
    table = Path(f"annotation/nguon-{batch}.md").read_text(encoding="utf-8")
    text = Path(f"annotation/{batch}.txt").read_text(encoding="utf-8")
    listed = set(re.findall(r"(?m)^(\d+)\. .+\(https://\S+\)$", table))
    for scenario, situation, split in re.findall(r"(?m)^## (\w+) (\w+) (\w+)", text):
        row = re.search(rf"(?m)^\| {scenario} {situation} \|.*$", table)[0]
        refs = set(re.findall(r"\[(\d+)\]", row))
        assert refs <= listed and (refs or split == "train"), row


def test_unfinished_or_stale_review_is_rejected():
    rows = parse_source(SOURCE, "t")
    with pytest.raises(ValueError, match="chưa duyệt"):
        apply_review(rows, "t", reviewed(rows, unsure=True))
    with pytest.raises(ValueError, match="không khớp"):
        apply_review(rows, "t", reviewed(rows) | {"hash": "cu"})


def test_public_rows_keep_only_whole_call_labels():
    def call(i, scam, split, origin="synthetic"):
        turns = [{"text": "alo"}, {"text": " "}, {"text": "chào"}]
        keys = {"id": f"{split}{scam}{i}", "lang": "vi", "origin": origin}
        return keys | {"is_scam": scam, "split": split, "turns": turns}

    rows = [call(i, y, s) for i in range(200) for y in (0, 1) for s in ("train", "test")]
    picked = public_rows([*rows, call(0, 1, "train", "real")])
    assert picked == public_rows([*rows, call(0, 1, "train", "real")])  # cùng seed, cùng kết quả
    assert [r["split"] for r in picked if r["origin"] == "real"] == ["test"]
    for r in picked:
        assert [t["text"] for t in r["turns"]] == ["alo", "chào"]
        known = r["split"] == "train" and not r["is_scam"]
        assert {t["risk"] for t in r["turns"]} == {0 if known else None}
        assert {t["tactics"] for t in r["turns"]} == {None}
    assert sum(r["split"] == "train" for r in picked) == 300

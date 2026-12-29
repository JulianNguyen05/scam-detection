import random
from pathlib import Path

import pytest

from scam.data.agreement import disagreements, kappa, measure, pair_turns
from scam.data.annotation import TACTIC_GUIDE, blind_set, parse_source, render
from scam.schema import Tactic

SOURCE = """
# cong_an scam call
C0 gia_danh | Tôi là công an.
R | Dạ.
C3 yeu_cau_tien khan_cap | Chuyển tiền ngay.
# shipper normal message
C1 yeu_cau_tien | Đơn 95 nghìn ạ.
R0 | Đúng đơn của anh.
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
    "bad", ["C | thiếu mức", "R de_doa | sai vai", "C0 bia_dat | nhãn lạ", "lạc dòng"]
)
def test_bad_source_is_rejected(bad):
    with pytest.raises(ValueError):
        parse_source(f"# x scam call\nC0 | mở đầu\n{bad}", "t")


def test_annotators_never_see_answers():
    html = render(blind_set(parse_source(SOURCE, "t"), "t"), "__DATA__")
    assert "Tôi là công an" in html
    for leak in ("is_scam", "scenario", "shipper", "risk", "ai_draft"):
        assert leak not in html


def test_text_cannot_close_the_script_tag():
    rows = parse_source("# x scam call\nC0 | </script><b>", "t")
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

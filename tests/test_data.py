import pytest

pytest.importorskip("sklearn")

from scam.data.public import (
    assign_groups,
    assign_splits,
    deduplicate,
    hold_out,
    match_translations,
    parse_turns,
)


def row(id, text, lang="en", scenario="refund", is_scam=1, origin="synthetic"):
    return {
        "id": id,
        "lang": lang,
        "scenario": scenario,
        "is_scam": is_scam,
        "origin": origin,
        "turns": parse_turns(text),
    }


def test_roles_do_not_leak_label():
    turns = parse_turns("Innocent: Hello.  Suspect: Hi, code 12: ok? Suspect: Bye")
    assert [(t["speaker"], t["text"]) for t in turns] == [
        ("receiver", "Hello."),
        ("caller", "Hi, code 12: ok? Bye"),
    ]
    assert parse_turns("B: Xin chào A: Vâng")[0]["speaker"] == "caller"
    assert turns[0]["risk"] is None  # chưa gán nhãn, không được mặc định là an toàn


def test_deduplicate_ignores_case_and_role_names_but_rejects_label_conflict():
    a, b = row("1", "caller: Hello John!"), row("2", "Suspect: hello, john")
    assert [r["id"] for r in deduplicate([a, b])] == ["1"]
    with pytest.raises(ValueError):
        deduplicate([a, b | {"is_scam": 0}])


def test_translation_is_matched_by_names_and_numbers():
    en = [
        row("e1", "caller: This is Karen, you owe 500 dollars. receiver: No"),
        row("e2", "caller: This is Kevin, refund of 1,250 dollars. receiver: Ok"),
    ]
    vi = [row("v1", "B: Tôi là Kevin, hoàn lại 1.250 đô la. A: Vâng", "vi")]
    assert (0, 1) in match_translations(vi, en)


def test_groups_never_cross_splits():
    rows = [
        row(f"{lang}{i}", f"caller: Agent Name{i} case {i}{i}{i} word{i} receiver: ok{i}", lang)
        for i in range(40)
        for lang in ("en", "vi")
    ]
    assign_groups(rows)
    assign_splits(rows, seed=1)
    splits = {}
    for r in rows:
        splits.setdefault(r["group_id"], set()).add(r["split"])
    assert all(len(s) == 1 for s in splits.values())
    assert {r["split"] for r in rows} == {"train", "val", "test"}


def test_hold_out_hides_scenario_and_its_near_duplicates():
    rows = [
        row("1", "caller: a", scenario="reward") | {"group_id": "g1", "split": "train"},
        row("2", "caller: b") | {"group_id": "g1", "split": "train"},
        row("3", "caller: c") | {"group_id": "g2", "split": "test"},
    ]
    result = {r["id"]: r["split"] for r in hold_out(rows, frozenset({"reward"}))}
    assert result == {"1": "test", "3": "train"}

import json

import pytest

pytest.importorskip("sklearn")
pytest.importorskip("torch")

import torch

from scam.models import early_warning
from scam.models.conversation import (
    UNLABELED,
    ConversationModel,
    joint_loss,
    make_loader,
    predict,
    tactic_weights,
    train,
)
from scam.models.training import load_tokenizer

WORDS = ["alo", "da", "congan", "khancap", "chuyentien", "hen", "mai"]
CFG = {
    "max_turn_tokens": 16,
    "batch_size": 4,
    "grad_accumulation": 1,
    "epochs": 25,
    "learning_rate": 5e-3,
    "head_learning_rate": 1e-2,
    "weight_decay": 0.0,
    "warmup_ratio": 0.0,
    "gru_size": 16,
    "dropout": 0.0,
}


def row(id, is_scam, *turns, split="train"):
    keys = ("text", "tactics", "risk")
    return {
        "id": id,
        "split": split,
        "lang": "vi",
        "source": "toy",
        "origin": "synthetic",
        "scenario": "toy",
        "is_scam": is_scam,
        "turns": [{"speaker": "unknown"} | dict(zip(keys, t, strict=True)) for t in turns],
    }


def scam(id, split="train"):
    # Lượt cuối giống hệt cuộc gọi bình thường: chỉ ngữ cảnh mới cho biết mức nguy cơ
    turns = [("congan", ["gia_danh"], 0), ("khancap", ["khan_cap"], 2), ("da", [], 2)]
    return row(id, 1, *turns, split=split)


def normal(id, split="train"):
    return row(id, 0, ("congan", ["gia_danh"], 0), ("hen mai", [], 0), ("da", [], 0), split=split)


def build(spec, context="gru"):
    torch.manual_seed(0)
    return ConversationModel(spec, context, CFG["gru_size"], 0.0).eval()


def run(model, tokenizer, rows):
    return predict(model, rows, make_loader(rows, tokenizer, CFG), torch.device("cpu"), None)


def test_future_turns_and_other_conversations_do_not_change_the_past(tiny_encoder):
    spec = tiny_encoder("modernbert", WORDS)
    model, tokenizer = build(spec), load_tokenizer(spec)
    past = [("alo", [], 0), ("congan", [], 0)]
    short = row("a", 0, *past)
    longer = row("b", 1, *past, ("khancap chuyentien", [], 3), ("da", [], 3))
    alone = run(model, tokenizer, [short])[0]["turns"]
    together = run(model, tokenizer, [short, longer])
    for i in range(2):
        for other in together:
            assert other["turns"][i]["p_risk"] == pytest.approx(alone[i]["p_risk"], abs=1e-5)
            assert other["turns"][i]["p_tactics"] == pytest.approx(alone[i]["p_tactics"], abs=1e-5)
    # Chiều ngược lại: quá khứ phải ảnh hưởng tới hiện tại
    changed = run(model, tokenizer, [row("c", 0, ("khancap", [], 0), past[1])])[0]["turns"][1]
    assert changed["p_risk"] != pytest.approx(alone[1]["p_risk"], abs=1e-5)


def test_without_gru_turns_are_independent(tiny_encoder):
    spec = tiny_encoder("modernbert", WORDS)
    model, tokenizer = build(spec, "none"), load_tokenizer(spec)
    a, b = run(
        model,
        tokenizer,
        [
            row("a", 0, ("alo", [], 0), ("da", [], 0)),
            row("b", 0, ("khancap", [], 0), ("da", [], 0)),
        ],
    )
    assert a["turns"][1]["p_risk"] == pytest.approx(b["turns"][1]["p_risk"], abs=1e-5)


def test_unlabeled_turns_do_not_affect_loss():
    tactic_logits, risk_logits = torch.randn(3, 8), torch.randn(3, 4)
    tactics, risk = torch.zeros(3, 8), torch.tensor([0, 1, UNLABELED])
    tactics[2] = UNLABELED
    weight = torch.ones(8)
    masked = joint_loss(tactic_logits, risk_logits, tactics, risk, weight)
    known = joint_loss(tactic_logits[:2], risk_logits[:2], tactics[:2], risk[:2], weight)
    assert masked.item() == pytest.approx(known.item())
    nothing = joint_loss(tactic_logits[2:], risk_logits[2:], tactics[2:], risk[2:], weight)
    assert nothing.item() == 0


def test_rare_tactics_weigh_more_but_are_capped():
    weights = tactic_weights([scam(str(i)) for i in range(10)])
    assert weights[0] == pytest.approx(2.0)  # gia_danh: 10 trên 30 lượt
    assert weights.max() == 10


def test_gru_learns_what_a_single_turn_cannot(tiny_encoder, tmp_path):
    spec, data = tiny_encoder("modernbert", WORDS), tmp_path / "toy.jsonl"
    rows = [
        make(f"{split}{i}", split)
        for split, n in (("train", 16), ("val", 4), ("test", 4))
        for i in range(n)
        for make in ([scam, normal][i % 2],)
    ]
    data.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    out = tmp_path / "runs"
    gru = train("tiny", spec, CFG, data, out, seed=0)
    none = train("tiny", spec, CFG, data, out, seed=0, context="none", keep_weights=False)
    assert gru["test"]["all"]["risk"]["macro_f1"] == 1.0
    assert none["test"]["all"]["risk"]["macro_f1"] < 1.0
    assert gru["test"]["all"]["alert"]["recall"] == 1.0
    assert train("tiny", spec, CFG, data, out, seed=0) == gru  # chạy lại thì bỏ qua

    # Trọng số đã lưu cho lại đúng dự đoán đã ghi
    run_dir = out / "toy--tiny-gru-s0"
    model = build(spec)
    model.load_state_dict(torch.load(run_dir / "model.pt", weights_only=True))
    test = [r for r in rows if r["split"] == "test"]
    again = run(model, load_tokenizer(spec), test)
    saved = [json.loads(x) for x in (run_dir / "predictions.jsonl").read_text().splitlines()]
    for a, b in zip(again, saved[4:], strict=True):
        assert a["turns"][-1]["p_risk"] == pytest.approx(b["turns"][-1]["p_risk"], abs=1e-3)
    assert not list((out / "toy--tiny-none-s0").glob("*.pt"))
    table = early_warning.compare(out)
    assert "| tiny | gru | toy | vi | 1 |" in table and "| tiny | none | toy | all | 1 |" in table


def test_unlabeled_data_is_refused(tiny_encoder, tmp_path):
    rows = [row(s, i, ("alo", None, None), split=s) for i, s in enumerate(("train", "val", "test"))]
    data = tmp_path / "raw.jsonl"
    data.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    with pytest.raises(SystemExit, match="chưa có nhãn"):
        train("tiny", tiny_encoder("modernbert", WORDS), CFG, data, tmp_path / "runs", seed=0)

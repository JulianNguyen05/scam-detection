import json

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("transformers")

from scam.analyzer import load_analyzer  # noqa: E402
from scam.models.conversation import ConversationModel  # noqa: E402
from scam.models.serving import risk_level  # noqa: E402
from scam.schema import Risk, Turn  # noqa: E402

CFG = {"max_turn_tokens": 12, "gru_size": 16, "dropout": 0.1}


@pytest.fixture
def run_dir(tiny_encoder, tmp_path):
    spec = tiny_encoder("modernbert", ["alo", "congan", "chuyentien"])
    torch.manual_seed(0)
    model = ConversationModel(spec, "gru", CFG["gru_size"], CFG["dropout"])
    path = tmp_path / "run"
    path.mkdir()
    torch.save({k: v.half() for k, v in model.state_dict().items()}, path / "model.pt")
    config = {"model": "tiny", "context": "gru", "data": "toy", "seed": 0}
    (path / "config.json").write_text(json.dumps(config | {"spec": spec, "train": CFG}))
    (path / "metrics.json").write_text(json.dumps({"threshold": 0.5}))
    return path


def test_missing_weights_means_no_model(tmp_path):
    assert load_analyzer(tmp_path) is None


def test_incomplete_model_is_an_error(run_dir):
    (run_dir / "metrics.json").unlink()
    with pytest.raises(FileNotFoundError):
        load_analyzer(run_dir)


@pytest.mark.parametrize(
    ("p", "threshold", "risk"),
    [
        ([0.4, 0.2, 0.1, 0.3], 0.3, Risk.CRITICAL),  # đạt ngưỡng dù mức 0 cao nhất
        ([0.1, 0.2, 0.6, 0.1], 0.8, Risk.SUSPICIOUS),  # chưa đạt ngưỡng dù mức 2 cao nhất
        ([0.7, 0.2, 0.1, 0.0], 0.5, Risk.SAFE),
    ],
)
def test_threshold_decides_alert(p, threshold, risk):
    assert risk_level(torch.tensor(p), threshold) is risk


def test_matches_training_time_prediction_and_batches(run_dir):
    """Nhiều lượt hơn một nhóm mã hoá vẫn phải ra đúng như chạy cả hội thoại một lần."""
    analyzer = load_analyzer(run_dir)
    texts = ["alo", "congan chuyentien", "chuyentien"] * 7
    enc = analyzer.tokenizer(texts, padding=True, return_tensors="pt")
    with torch.inference_mode():
        tactics, risks, _ = analyzer.model(enc["input_ids"], enc["attention_mask"], [len(texts)])
    result = analyzer.analyze([Turn(text=t) for t in texts])
    assert [t.text for t in result.turns] == texts
    for turn, a, b in zip(result.turns, tactics.sigmoid(), risks.softmax(-1), strict=True):
        assert turn.risk is risk_level(b, 0.5)
        assert [s.score for s in turn.tactics] == pytest.approx(a[a >= 0.5].tolist(), abs=1e-4)


def test_end_of_a_long_turn_is_read(run_dir):
    analyzer = load_analyzer(run_dir)
    seen = []
    encode = analyzer.model.encoder.forward
    analyzer.model.encoder.forward = lambda **k: seen.append(k["input_ids"]) or encode(**k)
    result = analyzer.analyze([Turn(text="alo " * 40 + "chuyentien"), Turn(text="alo")])
    last_word = analyzer.tokenizer.convert_tokens_to_ids("chuyentien")
    assert any((ids == last_word).any() for ids in seen)
    assert all(ids.shape[1] <= CFG["max_turn_tokens"] for ids in seen)
    assert len(result.turns) == 2

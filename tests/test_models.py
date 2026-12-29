import json

import numpy as np
import pytest

pytest.importorskip("sklearn")

from scam.models import baseline
from scam.models.evaluate import best_threshold, binary_metrics, compare

CFG = {
    "max_length": 32,
    "batch_size": 4,
    "grad_accumulation": 2,
    "epochs": 8,
    "learning_rate": 5e-3,
    "weight_decay": 0.0,
    "warmup_ratio": 0.0,
}


@pytest.fixture
def data(tmp_path):
    path = tmp_path / "toy.jsonl"
    rows = [
        {
            "id": f"{split}{i}",
            "split": split,
            "lang": "vi" if i % 4 < 2 else "en",
            "origin": "synthetic",
            "source": "toy",
            "scenario": "toy",
            "is_scam": i % 2,
            "turns": [{"speaker": "caller", "text": "otp money" if i % 2 else "hello friend"}],
        }
        for split, n in (("train", 24), ("val", 8), ("test", 8))
        for i in range(n)
    ]
    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    return path


def test_metrics_by_hand():
    labels, scores = np.array([1, 1, 0, 0]), np.array([0.9, 0.2, 0.8, 0.1])
    m = binary_metrics(labels, scores, 0.5)
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (1, 1, 1, 1)
    assert m["f1"] == m["false_alarm_rate"] == 0.5
    assert "f1" not in binary_metrics(labels[:2], scores[:2], 0.5)  # chỉ có một lớp


def test_threshold_is_not_extreme_when_validation_is_separable():
    scores = np.array([0.0001, 0.0002, 0.9998, 0.9999])
    assert best_threshold(np.array([0, 0, 1, 1]), scores) == pytest.approx(0.5)


def test_baseline_writes_complete_run(data, tmp_path):
    metrics = baseline.run(data, tmp_path / "runs")
    assert metrics["test"]["vi"]["f1"] == 1.0
    assert "| tfidf-lr | toy | 1 | 1.000 |" in compare(tmp_path / "runs")


@pytest.mark.parametrize("kind", ["modernbert", "xlm-roberta"])
def test_encoder_learns_saves_and_reloads(kind, data, tmp_path):
    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    from tokenizers import Tokenizer, models, pre_tokenizers

    from scam.models.encoder import ScamClassifier, train

    vocab = ["<s>", "<pad>", "</s>", "<unk>", "otp", "money", "hello", "friend"]
    raw = Tokenizer(models.WordLevel({w: i for i, w in enumerate(vocab)}, unk_token="<unk>"))
    raw.pre_tokenizer = pre_tokenizers.Whitespace()
    tiny = tmp_path / kind
    transformers.PreTrainedTokenizerFast(
        tokenizer_object=raw, pad_token="<pad>", unk_token="<unk>"
    ).save_pretrained(tiny)
    config = transformers.AutoConfig.for_model(
        kind,
        vocab_size=len(vocab),
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        max_position_embeddings=64,
        pad_token_id=1,
        bos_token_id=0,
        eos_token_id=2,
        cls_token_id=0,
        sep_token_id=2,
    )
    transformers.AutoModel.from_config(config).save_pretrained(tiny)

    spec, out = {"name": str(tiny)}, tmp_path / "runs"
    metrics = train("tiny", spec, CFG, data, out, seed=0)
    assert metrics["test"]["all"]["f1"] == 1.0
    assert metrics["history"][-1]["val_pr_auc"] == 1.0
    assert len(metrics["history"]) < CFG["epochs"]  # đạt tối đa trên val thì dừng sớm

    run_dir = next(out.iterdir())
    model = ScamClassifier(spec)
    model.load_state_dict(torch.load(run_dir / "model.pt", weights_only=True))
    assert train("tiny", spec, CFG, data, out, seed=0) == metrics  # chạy lại thì bỏ qua
    train("tiny", spec, CFG | {"epochs": 1}, data, tmp_path / "o2", seed=0, keep_weights=False)
    assert not list((tmp_path / "o2").rglob("*.pt"))
    with pytest.raises(SystemExit):
        train("tiny", spec, CFG | {"epochs": 1}, data, out, seed=0)


def test_encoder_refuses_missing_pretrained_weights(tmp_path):
    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    from safetensors.torch import load_file, save_file

    from scam.models.encoder import load_encoder

    config = transformers.ModernBertConfig(
        vocab_size=8,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        pad_token_id=1,
    )
    full = transformers.ModernBertForMaskedLM(config)
    full.save_pretrained(tmp_path)
    body = load_encoder({"name": str(tmp_path), "load_as": "masked_lm"})
    expected = full.model.state_dict()
    assert all(torch.equal(v, expected[k]) for k, v in body.state_dict().items())

    # Đổi tiền tố để tái hiện lỗi LFM2.5: không khớp tên nên không trọng số nào được nạp.
    path = tmp_path / "model.safetensors"
    renamed = {f"khac.{k}": v for k, v in load_file(path).items()}
    save_file(renamed, path, metadata={"format": "pt"})
    with pytest.raises(RuntimeError, match="không được nạp"):
        load_encoder({"name": str(tmp_path)})

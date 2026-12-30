"""Fine-tune một encoder để phân loại hội thoại lừa đảo / bình thường.

python -m scam.models.encoder --model mmbert --seed 42

Mọi encoder dùng chung đường mã này: cùng cách pooling, đầu ra, dữ liệu và siêu tham số.
"""

import argparse
import json
import random
import sys
import tomllib
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from transformers import AutoConfig, AutoModel, AutoModelForMaskedLM
from transformers.utils import logging as hf_logging

from scam.data.dataset import by_split, conversation_text, file_hash, load_rows
from scam.models.evaluate import best_threshold, binary_metrics, save_run
from scam.models.training import (
    device_name,
    finished_run,
    fit,
    load_tokenizer,
    parameter_groups,
    pick_device,
    seed_everything,
)


def load_encoder(spec: dict, pretrained: bool = True) -> nn.Module:
    """Nạp encoder đã huấn luyện trước; dừng ngay nếu có trọng số không được nạp.

    pretrained=False: chỉ dựng kiến trúc, dành cho lúc nạp trọng số đã fine-tune ngay sau đó.

    transformers chỉ cảnh báo khi thiếu trọng số rồi khởi tạo ngẫu nhiên phần đó.
    """
    masked_lm = spec.get("load_as") == "masked_lm"
    auto = AutoModelForMaskedLM if masked_lm else AutoModel
    source = {
        "revision": spec.get("revision"),
        "trust_remote_code": spec.get("trust_remote_code", False),
    }
    if not pretrained:
        config = AutoConfig.from_pretrained(spec["name"], **source)
        model = auto.from_config(
            config, dtype=torch.float32, trust_remote_code=source["trust_remote_code"]
        )
        return model.base_model if masked_lm else model
    hf_logging.set_verbosity_error()  # bảng LOAD REPORT được thay bằng kiểm tra bên dưới
    model, info = auto.from_pretrained(
        spec["name"],
        **source,
        dtype=torch.float32,
        output_loading_info=True,
    )
    # Đầu ra masked-LM và pooler không được dùng nên không cần xét.
    used = f"{model.base_model_prefix}." if masked_lm else ""
    missing = sorted(
        k for k in info["missing_keys"] if k.startswith(used) and not k.startswith("pooler.")
    )
    if missing or info["mismatched_keys"]:
        raise RuntimeError(
            f"{spec['name']}: {len(missing)} trọng số không được nạp, ví dụ {missing[:3]}"
        )
    return model.base_model if masked_lm else model


def mean_pool(encoder: nn.Module, ids: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    hidden = encoder(input_ids=ids, attention_mask=mask).last_hidden_state
    weight = mask.unsqueeze(-1).to(hidden.dtype)
    return (hidden * weight).sum(1) / weight.sum(1).clamp(min=1)


class ScamClassifier(nn.Module):
    def __init__(self, spec: dict):
        super().__init__()
        self.encoder = load_encoder(spec)
        self.dropout = nn.Dropout(0.1)
        self.head = nn.Linear(self.encoder.config.hidden_size, 1)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        pooled = mean_pool(self.encoder, input_ids, attention_mask)
        return self.head(self.dropout(pooled)).squeeze(-1)


def load_config(path: Path, model: str) -> tuple[dict, dict]:
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    return config["models"][model], config["train"]


def make_loader(rows, tokenizer, train_cfg, seed: int | None = None) -> DataLoader:
    """seed khác None: xáo trộn để huấn luyện. Ngược lại giữ nguyên thứ tự."""

    def collate(batch):
        enc = tokenizer(
            [conversation_text(r) for r in batch],
            truncation=True,
            max_length=train_cfg["max_length"],
            padding=True,
            return_tensors="pt",
        )
        labels = torch.tensor([r["is_scam"] for r in batch], dtype=torch.float32)
        return enc["input_ids"], enc["attention_mask"], labels

    shuffle = seed is not None
    return DataLoader(
        rows,
        batch_size=train_cfg["batch_size"] * (1 if shuffle else 4),
        shuffle=shuffle,
        generator=torch.Generator().manual_seed(seed) if shuffle else None,
        collate_fn=collate,
    )


@torch.inference_mode()
def predict(model, loader, device, amp) -> np.ndarray:
    model.eval()
    out = []
    for ids, mask, _ in loader:
        with torch.autocast(device.type, dtype=amp, enabled=amp is not None):
            logits = model(ids.to(device), mask.to(device))
        out.append(torch.sigmoid(logits.float()).cpu())
    return torch.cat(out).numpy()


def train(
    name: str,
    spec: dict,
    cfg: dict,
    data: Path,
    out: Path,
    seed: int,
    limit: int | None = None,
    keep_weights: bool = True,
) -> dict:
    run_dir = out / f"{data.stem}--{name}-s{seed}-lr{cfg['learning_rate']:g}"
    if limit:
        run_dir = run_dir.with_name(run_dir.name + "-thu")
    config = {
        "model": name + ("-thu" if limit else ""),
        "spec": spec,
        "seed": seed,
        "data": data.stem,
        "data_hash": file_hash(data),
        "train": cfg,
        "limit": limit,
    }
    if (old := finished_run(run_dir, config)) is not None:
        return old

    seed_everything(seed)
    rows = load_rows(data)
    parts = {s: by_split(rows, s) for s in ("train", "val", "test")}
    if limit:
        rng = random.Random(seed)
        parts = {s: rng.sample(r, min(limit, len(r))) for s, r in parts.items()}

    device, amp = pick_device()
    print(
        f"{name}: {device}, {amp or 'fp32'}, "
        + ", ".join(f"{s} {len(r)}" for s, r in parts.items())
    )
    tokenizer = load_tokenizer(spec)
    model = ScamClassifier(spec).to(device)
    loaders = {
        s: make_loader(r, tokenizer, cfg, seed if s == "train" else None) for s, r in parts.items()
    }

    loss_fn = nn.BCEWithLogitsLoss()
    val_labels = np.array([r["is_scam"] for r in parts["val"]])

    def loss(batch):
        ids, mask, labels = batch
        with torch.autocast(device.type, dtype=amp, enabled=amp is not None):
            logits = model(ids.to(device), mask.to(device))
        return loss_fn(logits.float(), labels.to(device))

    def validate():
        scores = predict(model, loaders["val"], device, amp)
        return binary_metrics(val_labels, scores, best_threshold(val_labels, scores))["pr_auc"]

    weights = run_dir / "model.pt"
    groups = parameter_groups(model, cfg["learning_rate"], cfg["weight_decay"])
    history, minutes = fit(
        model, groups, loaders["train"], loss, validate, cfg, weights, device, amp, "PR-AUC"
    )
    scores = {s: predict(model, loaders[s], device, amp) for s in ("val", "test")}
    if not keep_weights:
        weights.unlink()
    extra = {
        "history": history,
        "minutes": minutes,
        "parameters": sum(p.numel() for p in model.parameters()),
        "device": device_name(device),
    }
    return save_run(
        run_dir, config, (parts["val"], scores["val"]), (parts["test"], scores["test"]), extra
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", required=True, help="tên trong [models] của tệp cấu hình")
    p.add_argument("--config", type=Path, default=Path("configs/encoder.toml"))
    p.add_argument("--data", type=Path, default=Path("data/processed/public-v0.jsonl"))
    p.add_argument("--out", type=Path, default=Path("experiments"))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--lr", type=float, help="ghi đè learning_rate")
    p.add_argument("--epochs", type=int, help="ghi đè epochs")
    p.add_argument("--limit", type=int, help="chỉ lấy N mẫu mỗi tập, để chạy thử")
    p.add_argument("--discard-weights", action="store_true", help="xoá trọng số sau khi đánh giá")
    args = p.parse_args()
    spec, cfg = load_config(args.config, args.model)
    cfg |= {k: v for k, v in (("learning_rate", args.lr), ("epochs", args.epochs)) if v is not None}
    metrics = train(
        args.model, spec, cfg, args.data, args.out, args.seed, args.limit, not args.discard_weights
    )
    print(json.dumps(metrics["test"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

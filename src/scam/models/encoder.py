"""Fine-tune một encoder để phân loại hội thoại lừa đảo / bình thường.

python -m scam.models.encoder --model mmbert --seed 42

Mọi encoder dùng chung đường mã này: cùng cách pooling, đầu ra, dữ liệu và siêu tham số.
"""

import argparse
import json
import math
import random
import sys
import time
import tomllib
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from transformers import (
    AutoModel,
    AutoModelForMaskedLM,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
)
from transformers.utils import logging as hf_logging

from scam.data.dataset import by_split, conversation_text, file_hash, load_rows
from scam.models.evaluate import best_threshold, binary_metrics, save_run


def load_encoder(spec: dict) -> nn.Module:
    """Nạp encoder đã huấn luyện trước; dừng ngay nếu có trọng số không được nạp.

    transformers chỉ cảnh báo khi thiếu trọng số rồi khởi tạo ngẫu nhiên phần đó.
    """
    masked_lm = spec.get("load_as") == "masked_lm"
    hf_logging.set_verbosity_error()  # bảng LOAD REPORT được thay bằng kiểm tra bên dưới
    model, info = (AutoModelForMaskedLM if masked_lm else AutoModel).from_pretrained(
        spec["name"],
        revision=spec.get("revision"),
        trust_remote_code=spec.get("trust_remote_code", False),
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


class ScamClassifier(nn.Module):
    def __init__(self, spec: dict):
        super().__init__()
        self.encoder = load_encoder(spec)
        self.dropout = nn.Dropout(0.1)
        self.head = nn.Linear(self.encoder.config.hidden_size, 1)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
        return self.head(self.dropout(pooled)).squeeze(-1)


def load_config(path: Path, model: str) -> tuple[dict, dict]:
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    return config["models"][model], config["train"]


def pick_device() -> tuple[torch.device, torch.dtype | None]:
    if not torch.cuda.is_available():
        return torch.device("cpu"), None
    # T4 chỉ giả lập bf16 nên chậm; khi đó dùng fp16.
    native_bf16 = torch.cuda.is_bf16_supported(including_emulation=False)
    return torch.device("cuda"), torch.bfloat16 if native_bf16 else torch.float16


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
    done = run_dir / "metrics.json"
    if done.exists():
        old = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
        if {k: old.get(k) for k in config} != config:
            raise SystemExit(f"{run_dir} đã có kết quả với cấu hình khác. Hãy đổi --out.")
        print(f"{run_dir} đã hoàn tất, bỏ qua")
        return json.loads(done.read_text(encoding="utf-8"))

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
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
    tokenizer = AutoTokenizer.from_pretrained(
        spec["name"],
        revision=spec.get("revision"),
        trust_remote_code=spec.get("trust_remote_code", False),
    )
    tokenizer.padding_side = "right"
    model = ScamClassifier(spec).to(device)
    loaders = {
        s: make_loader(r, tokenizer, cfg, seed if s == "train" else None) for s, r in parts.items()
    }

    decay = [p for p in model.parameters() if p.ndim > 1]
    no_decay = [p for p in model.parameters() if p.ndim <= 1]
    optimizer = torch.optim.AdamW(
        [
            {"params": decay, "weight_decay": cfg["weight_decay"]},
            {"params": no_decay, "weight_decay": 0.0},
        ],
        lr=cfg["learning_rate"],
    )
    accumulation = cfg["grad_accumulation"]
    steps = math.ceil(len(loaders["train"]) / accumulation) * cfg["epochs"]
    scheduler = get_linear_schedule_with_warmup(optimizer, int(steps * cfg["warmup_ratio"]), steps)
    scaler = torch.amp.GradScaler(device.type, enabled=amp is torch.float16)
    loss_fn = nn.BCEWithLogitsLoss()
    val_labels = np.array([r["is_scam"] for r in parts["val"]])

    run_dir.mkdir(parents=True, exist_ok=True)
    weights = run_dir / "model.pt"
    best, history, started = -1.0, [], time.time()
    for epoch in range(1, cfg["epochs"] + 1):
        model.train()
        total, count = 0.0, len(loaders["train"])
        for i, (ids, mask, labels) in enumerate(loaders["train"], 1):
            with torch.autocast(device.type, dtype=amp, enabled=amp is not None):
                logits = model(ids.to(device), mask.to(device))
            loss = loss_fn(logits.float(), labels.to(device))
            if not torch.isfinite(loss):
                raise SystemExit("Loss không hữu hạn (NaN/inf). Hãy giảm learning rate.")
            scaler.scale(loss / accumulation).backward()
            total += loss.item()
            if i % accumulation == 0 or i == count:
                scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scale = scaler.get_scale()
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                if scaler.get_scale() >= scale:  # scale giảm nghĩa là bước vừa rồi bị bỏ qua
                    scheduler.step()
            if i % 100 == 0:
                print(f"  epoch {epoch} bước {i}/{count} loss {total / i:.4f}", flush=True)
        scores = predict(model, loaders["val"], device, amp)
        pr_auc = binary_metrics(val_labels, scores, best_threshold(val_labels, scores))["pr_auc"]
        history.append({"epoch": epoch, "train_loss": total / count, "val_pr_auc": pr_auc})
        print(f"epoch {epoch}: loss {total / count:.4f}, val PR-AUC {pr_auc:.4f}", flush=True)
        if pr_auc > best:
            best = pr_auc
            # Lưu fp16 để tiết kiệm Drive; đánh giá cuối dùng đúng bản đã lưu này.
            state = {
                k: v.half() if v.is_floating_point() else v for k, v in model.state_dict().items()
            }
            torch.save(state, weights)
        if best >= 1.0:  # không thể tốt hơn nên các epoch sau không bao giờ được chọn
            break

    model.load_state_dict(torch.load(weights, map_location=device, weights_only=True))
    scores = {s: predict(model, loaders[s], device, amp) for s in ("val", "test")}
    if not keep_weights:
        weights.unlink()
    extra = {
        "history": history,
        "minutes": round((time.time() - started) / 60, 1),
        "parameters": sum(p.numel() for p in model.parameters()),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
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

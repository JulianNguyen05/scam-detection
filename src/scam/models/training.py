"""Phần huấn luyện dùng chung cho mô hình cả hội thoại (encoder) và từng lượt nói (GRU)."""

import json
import math
import random
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch
from torch import nn
from transformers import AutoTokenizer, get_linear_schedule_with_warmup


def pick_device() -> tuple[torch.device, torch.dtype | None]:
    if not torch.cuda.is_available():
        return torch.device("cpu"), None
    # T4 chỉ giả lập bf16 nên chậm; khi đó dùng fp16.
    native_bf16 = torch.cuda.is_bf16_supported(including_emulation=False)
    return torch.device("cuda"), torch.bfloat16 if native_bf16 else torch.float16


def device_name(device: torch.device) -> str:
    return torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu"


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def load_tokenizer(spec: dict):
    tokenizer = AutoTokenizer.from_pretrained(
        spec["name"],
        revision=spec.get("revision"),
        trust_remote_code=spec.get("trust_remote_code", False),
    )
    tokenizer.padding_side = "right"
    return tokenizer


def finished_run(run_dir: Path, config: dict) -> dict | None:
    """Kết quả cũ nếu lần chạy đã xong; dừng nếu thư mục thuộc về cấu hình khác."""
    done = run_dir / "metrics.json"
    if not done.exists():
        return None
    old = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    if {k: old.get(k) for k in config} != config:
        raise SystemExit(f"{run_dir} đã có kết quả với cấu hình khác. Hãy đổi --out.")
    print(f"{run_dir} đã hoàn tất, bỏ qua")
    return json.loads(done.read_text(encoding="utf-8"))


def parameter_groups(module: nn.Module, lr: float, weight_decay: float) -> list[dict]:
    parameters = list(module.parameters())
    return [
        {"params": [p for p in parameters if p.ndim > 1], "lr": lr, "weight_decay": weight_decay},
        {"params": [p for p in parameters if p.ndim <= 1], "lr": lr, "weight_decay": 0.0},
    ]


def fit(
    model: nn.Module,
    groups: list[dict],
    loader,
    loss_fn: Callable[[tuple], torch.Tensor],
    validate: Callable[[], float],
    cfg: dict,
    weights: Path,
    device: torch.device,
    amp: torch.dtype | None,
    metric: str,
) -> tuple[list[dict], float]:
    """Huấn luyện, giữ epoch có điểm val cao nhất và nạp lại đúng bản đó vào model.

    loss_fn nhận một batch, trả về loss; validate trả về điểm trên val, tối đa 1,0.
    """
    optimizer = torch.optim.AdamW(groups)
    accumulation, count = cfg["grad_accumulation"], len(loader)
    steps = math.ceil(count / accumulation) * cfg["epochs"]
    scheduler = get_linear_schedule_with_warmup(optimizer, int(steps * cfg["warmup_ratio"]), steps)
    scaler = torch.amp.GradScaler(device.type, enabled=amp is torch.float16)

    weights.parent.mkdir(parents=True, exist_ok=True)
    best, history, started = -1.0, [], time.time()
    for epoch in range(1, cfg["epochs"] + 1):
        model.train()
        total = 0.0
        for i, batch in enumerate(loader, 1):
            loss = loss_fn(batch)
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
        score = validate()
        key = "val_" + metric.lower().replace("-", "_").replace(" ", "_")
        history.append({"epoch": epoch, "train_loss": total / count, key: score})
        print(f"epoch {epoch}: loss {total / count:.4f}, val {metric} {score:.4f}", flush=True)
        if score > best:
            best = score
            # Lưu fp16 để tiết kiệm Drive; đánh giá cuối dùng đúng bản đã lưu này.
            state = {
                k: v.half() if v.is_floating_point() else v for k, v in model.state_dict().items()
            }
            torch.save(state, weights)
        if best >= 1.0:  # không thể tốt hơn nên các epoch sau không bao giờ được chọn
            break
    model.load_state_dict(torch.load(weights, map_location=device, weights_only=True))
    return history, round((time.time() - started) / 60, 1)

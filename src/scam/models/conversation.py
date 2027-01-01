"""Nhận diện thủ đoạn và mức nguy cơ tại từng lượt nói, theo diễn biến hội thoại.

python -m scam.models.conversation --model mmbert --data data/processed/vi-v3-nhap.jsonl

Encoder đọc từng lượt, GRU một chiều nhớ các lượt trước. --context none bỏ GRU để đo xem
ngữ cảnh hội thoại giúp được bao nhiêu.

Hai ngữ cảnh học thêm phần đoán trước, chỉ dựa vào các lượt đã qua:
gru-doan3   trong 3 lượt tới kẻ lừa đảo có đòi tiền, đòi thông tin hay bảo cài ứng dụng không
gru-doancuoc  cả cuộc này có phải lừa đảo không (mốc so sánh đơn giản hơn)
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path

import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence
from torch.utils.data import DataLoader

from scam.data.dataset import by_split, file_hash, load_rows
from scam.models import early_warning
from scam.models.encoder import load_encoder, mean_pool
from scam.models.evaluate import versions, write_json
from scam.models.training import (
    device_name,
    finished_run,
    fit,
    load_tokenizer,
    parameter_groups,
    pick_device,
    seed_everything,
)
from scam.schema import Risk, Tactic

TACTICS = [t.value for t in Tactic]
CONTEXTS = ("gru", "none", "gru-doan3", "gru-doancuoc")
HORIZON = 3  # số lượt nhìn trước của gru-doan3
UNLABELED = -100


class ConversationModel(nn.Module):
    def __init__(self, spec: dict, context: str, gru_size: int, dropout: float, pretrained=True):
        super().__init__()
        self.encoder = load_encoder(spec, pretrained)
        size = self.encoder.config.hidden_size
        self.dropout = nn.Dropout(dropout)
        # Một chiều: BiGRU sẽ nhìn thấy lượt tương lai và làm sai kết quả cảnh báo sớm.
        self.gru = nn.GRU(size, gru_size, batch_first=True) if context != "none" else None
        features = size + (gru_size if self.gru else 0)
        self.tactic_head = nn.Linear(features, len(TACTICS))
        self.risk_head = nn.Linear(features, len(Risk))
        self.forecast_head = nn.Linear(features, 1) if "doan" in context else None

    def forward(
        self, input_ids: torch.Tensor, attention_mask: torch.Tensor, lengths: list[int]
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """Trả về logit thủ đoạn, mức nguy cơ và đoán trước (None nếu không có phần này).

        Các lượt của mọi hội thoại xếp nối tiếp; lengths là số lượt của từng hội thoại.
        """
        return self.classify(mean_pool(self.encoder, input_ids, attention_mask), lengths)

    def classify(
        self, vectors: torch.Tensor, lengths: list[int]
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """Phần sau encoder, tách riêng để web mã hoá từng nhóm lượt nhỏ rồi mới chạy GRU."""
        turns = self.dropout(vectors)
        if self.gru:
            # Đệm ở cuối nên GRU một chiều không đọc phần đệm trước lượt thật.
            states, _ = self.gru(pad_sequence(turns.split(lengths), batch_first=True))
            states = torch.cat([s[:n] for s, n in zip(states, lengths, strict=True)])
            turns = torch.cat([turns, self.dropout(states)], dim=-1)
        forecast = self.forecast_head(turns).squeeze(-1) if self.forecast_head else None
        return self.tactic_head(turns), self.risk_head(turns), forecast


def forecast_targets(conversation: dict, context: str) -> list[float]:
    """Nhãn đoán trước tại từng lượt, suy ra từ nhãn thủ đoạn đã có.

    Cuộc bình thường cũng có lúc nhắc đóng tiền, nên chỉ tính yêu cầu trong cuộc lừa đảo.
    """
    turns, scam = conversation["turns"], bool(conversation["is_scam"])
    if context == "gru-doancuoc":
        return [float(scam)] * len(turns)
    if scam and any(t["tactics"] is None for t in turns):
        return [float(UNLABELED)] * len(turns)  # không biết lượt nào đòi tiền
    asks = [scam and bool(early_warning.HARMFUL & set(t["tactics"] or ())) for t in turns]
    return [float(any(asks[i + 1 : i + 1 + HORIZON])) for i in range(len(turns))]


def make_loader(rows, tokenizer, cfg, seed: int | None = None, context: str = "gru") -> DataLoader:
    """seed khác None: xáo trộn để huấn luyện. Vai người nói bị bỏ vì ASR không cung cấp."""

    def collate(batch):
        turns = [t for r in batch for t in r["turns"]]
        enc = tokenizer(
            [t["text"] for t in turns],
            truncation=True,
            max_length=cfg["max_turn_tokens"],
            padding=True,
            return_tensors="pt",
        )
        tactics = torch.tensor(
            [
                [UNLABELED if t["tactics"] is None else int(x in t["tactics"]) for x in TACTICS]
                for t in turns
            ],
            dtype=torch.float32,
        )
        risk = torch.tensor([UNLABELED if t["risk"] is None else t["risk"] for t in turns])
        lengths = [len(r["turns"]) for r in batch]
        forecast = torch.tensor([y for r in batch for y in forecast_targets(r, context)])
        return enc["input_ids"], enc["attention_mask"], lengths, tactics, risk, forecast

    shuffle = seed is not None
    return DataLoader(
        rows,
        batch_size=cfg["batch_size"] * (1 if shuffle else 4),
        shuffle=shuffle,
        generator=torch.Generator().manual_seed(seed) if shuffle else None,
        collate_fn=collate,
    )


def tactic_weights(rows: list[dict]) -> torch.Tensor:
    """Thủ đoạn hiếm được tăng trọng số, tối đa 10 lần."""
    labels = [t["tactics"] for r in rows for t in r["turns"] if t["tactics"] is not None]
    positive = torch.tensor([sum(x in t for t in labels) for x in TACTICS], dtype=torch.float32)
    return ((len(labels) - positive) / positive.clamp(min=1)).clamp(1, 10)


def joint_loss(tactic_logits, risk_logits, tactics, risk, pos_weight) -> torch.Tensor:
    """Tổng loss hai nhiệm vụ; lượt chưa gán nhãn không đóng góp."""
    known = tactics[:, 0] != UNLABELED
    loss = tactic_logits.sum() * 0 + risk_logits.sum() * 0
    if known.any():
        loss = loss + nn.functional.binary_cross_entropy_with_logits(
            tactic_logits[known], tactics[known], pos_weight=pos_weight
        )
    if (risk != UNLABELED).any():
        loss = loss + nn.functional.cross_entropy(risk_logits, risk, ignore_index=UNLABELED)
    return loss


@torch.inference_mode()
def predict(model, rows, loader, device, amp) -> list[dict]:
    model.eval()
    tactics, risks, forecasts = [], [], []
    for ids, mask, lengths, *_ in loader:
        with torch.autocast(device.type, dtype=amp, enabled=amp is not None):
            a, b, f = model(ids.to(device), mask.to(device), lengths)
        tactics += torch.sigmoid(a.float()).cpu().tolist()
        risks += torch.softmax(b.float(), dim=-1).cpu().tolist()
        forecasts += [None] * len(a) if f is None else torch.sigmoid(f.float()).cpu().tolist()
    predicted = iter(zip(tactics, risks, forecasts, strict=True))
    keys = ("id", "split", "lang", "source", "origin", "scenario", "is_scam")
    return [
        {k: r[k] for k in keys}
        | {
            "turns": [
                {"tactics": t["tactics"], "risk": t["risk"], "p_tactics": p, "p_risk": q}
                | ({} if f is None else {"p_forecast": f})
                for t, (p, q, f) in zip(r["turns"], predicted, strict=False)
            ]
        }
        for r in rows
    ]


def train(
    name: str,
    spec: dict,
    cfg: dict,
    data: Path,
    out: Path,
    seed: int,
    context: str = "gru",
    memorize: bool = False,
    keep_weights: bool = True,
) -> dict:
    """memorize: huấn luyện và chấm trên cùng dữ liệu, chỉ để chắc chắn mã học được."""
    suffix = "-hoc-thuoc" if memorize else ""
    run_dir = out / f"{data.stem}--{name}-{context}-s{seed}{suffix}"
    config = {
        "model": name + suffix,
        "context": context,
        "spec": spec,
        "seed": seed,
        "data": data.stem,
        "data_hash": file_hash(data),
        "train": cfg,
    }
    if (old := finished_run(run_dir, config)) is not None:
        return old

    seed_everything(seed)
    rows = load_rows(data)
    parts = {
        s: [r | {"split": s} for r in rows] if memorize else by_split(rows, s)
        for s in ("train", "val", "test")
    }
    if empty := [s for s, r in parts.items() if not r]:
        raise SystemExit(f"{data} không có tập {', '.join(empty)}")
    for s, r in parts.items():
        labeled = [t for x in r for t in x["turns"]]
        for key in ("tactics", "risk"):
            if all(t[key] is None for t in labeled):
                raise SystemExit(f"tập {s} chưa có nhãn {key} nào")
    if {r["is_scam"] for r in parts["val"]} != {0, 1}:
        raise SystemExit("tập val cần có cả hội thoại lừa đảo và bình thường")

    device, amp = pick_device()
    print(
        f"{name}, ngữ cảnh {context}: {device}, {amp or 'fp32'}, "
        + ", ".join(f"{s} {len(r)}" for s, r in parts.items())
    )
    tokenizer = load_tokenizer(spec)
    model = ConversationModel(spec, context, cfg["gru_size"], cfg["dropout"]).to(device)
    loaders = {
        s: make_loader(r, tokenizer, cfg, seed if s == "train" else None, context)
        for s, r in parts.items()
    }
    pos_weight = tactic_weights(parts["train"]).to(device)
    ahead = torch.tensor([y for r in parts["train"] for y in forecast_targets(r, context)])
    ahead = ahead[ahead != UNLABELED]
    ahead_weight = ((1 - ahead).sum() / ahead.sum().clamp(min=1)).clamp(max=10).to(device)

    def loss(batch):
        ids, mask, lengths, tactics, risk, forecast = batch
        with torch.autocast(device.type, dtype=amp, enabled=amp is not None):
            a, b, f = model(ids.to(device), mask.to(device), lengths)
        total = joint_loss(a.float(), b.float(), tactics.to(device), risk.to(device), pos_weight)
        known = forecast != UNLABELED
        if f is not None and known.any():
            total = total + nn.functional.binary_cross_entropy_with_logits(
                f.float()[known], forecast[known].to(device), pos_weight=ahead_weight
            )
        return total

    def validate():
        predictions = predict(model, parts["val"], loaders["val"], device, amp)
        tactic = early_warning.tactic_metrics(predictions)["macro_f1"] or 0.0
        return (tactic + early_warning.risk_metrics(predictions)["macro_f1"]) / 2

    heads = nn.ModuleList(
        m for m in (model.gru, model.tactic_head, model.risk_head, model.forecast_head) if m
    )
    groups = parameter_groups(model.encoder, cfg["learning_rate"], cfg["weight_decay"])
    groups += parameter_groups(heads, cfg["head_learning_rate"], cfg["weight_decay"])
    weights = run_dir / "model.pt"
    history, minutes = fit(
        model, groups, loaders["train"], loss, validate, cfg, weights, device, amp, "macro F1"
    )
    val, test = (predict(model, parts[s], loaders[s], device, amp) for s in ("val", "test"))
    if not keep_weights:
        weights.unlink()

    metrics = early_warning.score_run(val, test) | {
        "history": history,
        "minutes": minutes,
        "parameters": sum(p.numel() for p in model.parameters()),
        "device": device_name(device),
    }
    with (run_dir / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in val + test)
    write_json(run_dir / "config.json", config | {"versions": versions()})
    # Ghi cuối cùng: có metrics.json nghĩa là lần chạy đã hoàn tất.
    write_json(run_dir / "metrics.json", metrics)
    return metrics


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", required=True, help="tên trong [models] của configs/encoder.toml")
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--context", choices=CONTEXTS, default="gru")
    p.add_argument("--config", type=Path, default=Path("configs/conversation.toml"))
    p.add_argument("--encoders", type=Path, default=Path("configs/encoder.toml"))
    p.add_argument("--out", type=Path, default=Path("experiments/hoi-thoai"))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--epochs", type=int, help="ghi đè epochs")
    p.add_argument("--memorize", action="store_true", help="học thuộc dữ liệu để bắt lỗi mã")
    p.add_argument("--discard-weights", action="store_true", help="xoá trọng số sau khi đánh giá")
    args = p.parse_args()
    spec = tomllib.loads(args.encoders.read_text(encoding="utf-8"))["models"][args.model]
    cfg = tomllib.loads(args.config.read_text(encoding="utf-8"))["train"]
    if args.epochs:
        cfg["epochs"] = args.epochs
    metrics = train(
        args.model,
        spec,
        cfg,
        args.data,
        args.out,
        args.seed,
        args.context,
        args.memorize,
        not args.discard_weights,
    )
    print(json.dumps(metrics["test"]["all"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

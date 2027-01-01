"""Chạy mô hình hội thoại đã huấn luyện cho web.

Thư mục mô hình là thư mục một lần chạy của scam.models.conversation, cần ba tệp:
model.pt, config.json và metrics.json (chứa ngưỡng cảnh báo đã chọn trên tập val).
"""

import json
from pathlib import Path
from threading import Lock

import torch

from scam.analyzer import ALERT_LEVEL, summarize
from scam.models.conversation import ConversationModel
from scam.models.early_warning import TACTIC_THRESHOLD, TACTICS
from scam.models.encoder import mean_pool
from scam.models.training import load_tokenizer
from scam.schema import AnalysisResult, Risk, TacticScore, Turn, TurnResult

ENCODE_BATCH = 16  # số đoạn mã hoá một lúc, giữ bộ nhớ ổn định khi hội thoại dài


def risk_level(p_risk: torch.Tensor, threshold: float) -> Risk:
    """Ngưỡng quyết định có cảnh báo hay không, để web khớp với kết quả đo.

    Trong từng nhóm (dưới hoặc từ mức cảnh báo trở lên), chọn mức có xác suất cao nhất.
    """
    if p_risk[ALERT_LEVEL:].sum() >= threshold:
        return Risk(ALERT_LEVEL + int(p_risk[ALERT_LEVEL:].argmax()))
    return Risk(int(p_risk[:ALERT_LEVEL].argmax()))


class ConversationAnalyzer:
    def __init__(self, run_dir: Path):
        config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
        metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
        spec, cfg = config["spec"], config["train"]
        self.version = f"{config['model']}-{config['context']}-{config['data']}-s{config['seed']}"
        # Mô hình có phần đoán trước dùng ngưỡng giữ báo nhầm trong mức cho phép
        forecasting = "doan" in config["context"]
        self.threshold = metrics["early_threshold" if forecasting else "threshold"]
        self.max_tokens = cfg["max_turn_tokens"]
        self.tokenizer = load_tokenizer(spec)
        self.model = ConversationModel(
            spec, config["context"], cfg["gru_size"], cfg["dropout"], pretrained=False
        )
        state = torch.load(run_dir / "model.pt", map_location="cpu", weights_only=True)
        self.model.load_state_dict(state)
        self.model.eval()
        self.lock = Lock()  # mỗi lượt suy luận đã dùng hết nhân CPU, chạy chồng chỉ chậm hơn

    @torch.inference_mode()
    def analyze(self, turns: list[Turn]) -> AnalysisResult:
        # Lượt dài hơn lúc huấn luyện được chia thành nhiều đoạn, không cắt bỏ phần đuôi.
        enc = self.tokenizer(
            [t.text for t in turns],
            truncation=True,
            max_length=self.max_tokens,
            stride=self.max_tokens // 6,
            return_overflowing_tokens=True,
        )
        owner = torch.tensor(enc["overflow_to_sample_mapping"])
        with self.lock:
            vectors = []
            for i in range(0, len(owner), ENCODE_BATCH):
                part = {k: enc[k][i : i + ENCODE_BATCH] for k in ("input_ids", "attention_mask")}
                batch = self.tokenizer.pad(part, return_tensors="pt")
                vectors.append(
                    mean_pool(self.model.encoder, batch["input_ids"], batch["attention_mask"])
                )
            tactic_logits, risk_logits, forecast_logits = self.model.classify(
                torch.cat(vectors), [len(owner)]
            )
        tactics, risks = tactic_logits.sigmoid(), risk_logits.softmax(-1)
        if forecast_logits is None:
            coming = torch.zeros(len(owner), dtype=torch.bool)
        else:
            coming = forecast_logits.sigmoid() >= self.threshold

        results = []
        for i, turn in enumerate(turns):
            pieces = owner == i
            scores = tactics[pieces].amax(0).tolist()
            risk = max(risk_level(p, self.threshold) for p in risks[pieces])
            forecast = risk < ALERT_LEVEL and bool(coming[pieces].any())
            results.append(
                TurnResult(
                    index=i,
                    text=turn.text,
                    risk=ALERT_LEVEL if forecast else risk,
                    forecast=forecast,
                    tactics=[
                        TacticScore(id=t, score=s)
                        for t, s in zip(TACTICS, scores, strict=True)
                        if s >= TACTIC_THRESHOLD
                    ],
                )
            )
        return summarize(results, self.version)

"""Chỉ số cho bài toán lừa đảo / bình thường và lưu vết từng lần chạy.

python -m scam.models.evaluate experiments   # in bảng so sánh
"""

import json
import platform
import statistics
import sys
from collections import defaultdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve

from scam.data.dataset import load_rows


def best_threshold(labels: np.ndarray, scores: np.ndarray) -> float:
    """Ngưỡng cho F1 cao nhất. Chỉ gọi trên tập val.

    Lấy điểm giữa của khoảng cho cùng F1 thay vì mép trên. Khi mô hình tách hoàn toàn hai
    lớp trên val, mép trên nằm sát 1,0 và làm bỏ sót gần hết mẫu lạ.
    """
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    upper = float(thresholds[int(np.argmax(f1[:-1]))])
    below = scores[scores < upper]
    return (upper + float(below.max())) / 2 if len(below) else upper


def binary_metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    labels, pred = labels.astype(bool), scores >= threshold
    tp, fp = int((pred & labels).sum()), int((pred & ~labels).sum())
    fn, tn = int((~pred & labels).sum()), int((~pred & ~labels).sum())
    recall = tp / (tp + fn) if tp + fn else None
    out = {"n": len(labels), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "recall": recall}
    if labels.all() or not labels.any():
        return out  # một lớp: precision, F1 và PR-AUC không có ý nghĩa
    return out | {
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn),
        "false_alarm_rate": fp / (fp + tn),
        "pr_auc": float(average_precision_score(labels, scores)),
    }


def evaluate(rows: list[dict], scores: np.ndarray, threshold: float) -> dict:
    """Tính trên dữ liệu tổng hợp theo từng ngôn ngữ; dữ liệu thật báo cáo riêng."""
    real = np.array([r["origin"] == "real" for r in rows])
    lang = np.array([r["lang"] for r in rows])
    labels = np.array([r["is_scam"] for r in rows])
    slices = {"all": ~real, "vi": ~real & (lang == "vi"), "en": ~real & (lang == "en")}
    slices["real"] = real
    return {
        name: binary_metrics(labels[m], scores[m], threshold)
        for name, m in slices.items()
        if m.any()
    }


def _versions() -> dict:
    out = {"python": platform.python_version()}
    for package in ("numpy", "scikit-learn", "torch", "transformers"):
        try:
            out[package] = version(package)
        except PackageNotFoundError:
            pass
    return out


def score_run(val: tuple[list[dict], np.ndarray], test: tuple[list[dict], np.ndarray]) -> dict:
    threshold = best_threshold(np.array([r["is_scam"] for r in val[0]]), val[1])
    return {
        "threshold": threshold,
        "val": evaluate(*val, threshold),
        "test": evaluate(*test, threshold),
    }


def rescore(run_dir: Path) -> dict:
    """Tính lại chỉ số từ dự đoán đã lưu, để đổi cách chấm mà không cần huấn luyện lại."""
    rows = load_rows(run_dir / "predictions.jsonl")
    for r in rows:  # các lần chạy đầu chưa lưu origin
        r.setdefault("origin", "real" if r["source"] == "youtube-en" else "synthetic")
    parts = ([r for r in rows if r["split"] == s] for s in ("val", "test"))
    return score_run(*((p, np.array([r["score"] for r in p])) for p in parts))


def save_run(
    run_dir: Path,
    config: dict,
    val: tuple[list[dict], np.ndarray],
    test: tuple[list[dict], np.ndarray],
    extra: dict | None = None,
) -> dict:
    metrics = {**score_run(val, test), **(extra or {})}
    run_dir.mkdir(parents=True, exist_ok=True)
    with (run_dir / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for rows, scores in (val, test):
            for r, s in zip(rows, scores, strict=True):
                keys = ("id", "split", "lang", "source", "origin", "scenario", "is_scam")
                f.write(json.dumps({k: r[k] for k in keys} | {"score": float(s)}) + "\n")
    _write_json(run_dir / "config.json", config | {"versions": _versions()})
    # Ghi cuối cùng: có metrics.json nghĩa là lần chạy đã hoàn tất.
    _write_json(run_dir / "metrics.json", metrics)
    return metrics


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compare(root: Path) -> str:
    """Bảng Markdown: trung bình ± độ lệch chuẩn theo seed của từng cấu hình."""
    runs = defaultdict(list)
    for path in sorted(root.glob("*/metrics.json")):
        config = json.loads(path.with_name("config.json").read_text(encoding="utf-8"))
        key = (
            config["data"],
            config["data_hash"],
            config["model"],
            json.dumps(config["train"], sort_keys=True),
        )
        runs[key].append(rescore(path.parent)["test"])

    def cell(tests: list[dict], part: str, metric: str) -> str:
        values = [t[part][metric] for t in tests if t.get(part, {}).get(metric) is not None]
        if not values:
            return "-"
        spread = f" ± {statistics.stdev(values):.3f}" if len(values) > 1 else ""
        return f"{statistics.mean(values):.3f}{spread}"

    columns = [
        ("F1 vi", "vi", "f1"),
        ("F1 en", "en", "f1"),
        ("PR-AUC", "all", "pr_auc"),
        ("Báo động giả", "all", "false_alarm_rate"),
        ("Recall YouTube", "real", "recall"),
    ]
    lines = [
        "| Mô hình | Dữ liệu | Số seed | " + " | ".join(c[0] for c in columns) + " |",
        "|---" * (len(columns) + 3) + "|",
    ]
    for (data, _, model, _), tests in runs.items():
        cells = [cell(tests, part, metric) for _, part, metric in columns]
        lines.append(f"| {model} | {data} | {len(tests)} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(compare(Path(sys.argv[1] if len(sys.argv) > 1 else "experiments")))

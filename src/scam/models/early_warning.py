"""Chỉ số theo từng lượt nói: thủ đoạn, mức nguy cơ và khả năng cảnh báo sớm.

Mỗi hội thoại đã dự đoán là một dict: nhãn hội thoại, và mỗi lượt có nhãn thật (tactics, risk;
None nếu chưa gán) cùng dự đoán (p_tactics, p_risk).
"""

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from scam.analyzer import ALERT_LEVEL
from scam.data.agreement import kappa
from scam.models.evaluate import best_threshold, binary_metrics
from scam.schema import Risk, Tactic

TACTICS = [t.value for t in Tactic]
HARMFUL = {Tactic.INFO_REQUEST, Tactic.MONEY_REQUEST, Tactic.APP_INSTALL}
TACTIC_THRESHOLD = 0.5
FALSE_ALARM_BUDGET = 0.1  # mức báo nhầm cho phép trên val khi so độ sớm giữa các mô hình


def _f1(gold: np.ndarray, pred: np.ndarray) -> float | None:
    total = int(gold.sum() + pred.sum())
    return 2 * int((gold & pred).sum()) / total if total else None


def _mean(values: list[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return statistics.mean(known) if known else None


def tactic_metrics(conversations: list[dict]) -> dict:
    turns = [t for c in conversations for t in c["turns"] if t["tactics"] is not None]
    if not turns:
        return {}
    gold = np.array([[t in x["tactics"] for t in TACTICS] for x in turns])
    pred = np.array([x["p_tactics"] for x in turns]) >= TACTIC_THRESHOLD
    f1 = {t: _f1(gold[:, i], pred[:, i]) for i, t in enumerate(TACTICS)}
    # Nhãn không có trong nhãn thật thì bỏ khỏi trung bình, nhưng support cho biết điều đó.
    support = dict(zip(TACTICS, gold.sum(0).tolist(), strict=True))
    return {"macro_f1": _mean([f1[t] for t in TACTICS if support[t]]), "f1": f1, "support": support}


def risk_metrics(conversations: list[dict]) -> dict:
    turns = [t for c in conversations for t in c["turns"] if t["risk"] is not None]
    if not turns:
        return {}
    gold = np.array([t["risk"] for t in turns])
    pred = np.array([t["p_risk"] for t in turns]).argmax(1)
    confusion = np.zeros((len(Risk), len(Risk)), dtype=int)
    np.add.at(confusion, (gold, pred), 1)
    present = sorted(set(gold.tolist()))
    return {
        "macro_f1": _mean([_f1(gold == k, pred == k) for k in present]),
        "qwk": kappa(list(zip(gold.tolist(), pred.tolist(), strict=True)), len(Risk)),
        "confusion": confusion.tolist(),  # hàng: nhãn thật, cột: dự đoán
    }


def alert_scores(conversation: dict) -> list[float]:
    """Điểm cảnh báo tại từng lượt, chỉ dựa trên các lượt đã qua.

    Mô hình có phần đoán trước thì báo khi đang nguy hiểm hoặc sắp nguy hiểm.
    """
    return [
        max(sum(t["p_risk"][ALERT_LEVEL:]), t.get("p_forecast", 0.0)) for t in conversation["turns"]
    ]


def alert_metrics(conversations: list[dict], threshold: float) -> dict:
    """Coi một hội thoại là bị cảnh báo khi có ít nhất một lượt vượt ngưỡng."""
    labels = np.array([c["is_scam"] for c in conversations])
    scores = [alert_scores(c) for c in conversations]
    out = binary_metrics(labels, np.array([max(s) for s in scores]), threshold)

    first, lead, in_time, requests = [], [], 0, 0
    for c, s in zip(conversations, scores, strict=True):
        if not c["is_scam"]:
            continue
        alert = next((i for i, x in enumerate(s) if x >= threshold), None)
        if alert is not None:
            first.append(alert + 1)
        harm = next(
            (i for i, t in enumerate(c["turns"]) if HARMFUL & set(t["tactics"] or ())), None
        )
        if harm is None:
            continue
        requests += 1
        if alert is not None and alert < harm:
            lead.append(harm - alert)
        in_time += alert is not None and alert <= harm
    return out | {
        # Đọc kèm recall: chỉ tính trên các hội thoại có cảnh báo
        "median_first_alert": statistics.median(first) if first else None,
        "scams_with_request": requests,
        "before_request": len(lead) / requests if requests else None,
        "median_lead": statistics.median(lead) if lead else None,  # sớm hơn yêu cầu mấy lượt
        "by_request": in_time / requests if requests else None,
    }


def tradeoff(conversations: list[dict]) -> list[dict]:
    """Đường đánh đổi giữa độ sớm và báo động giả, để vẽ hình trong báo cáo."""
    keys = ("recall", "false_alarm_rate", "median_first_alert", "before_request")
    rows = []
    for threshold in np.linspace(0.05, 0.95, 19).round(2).tolist():
        m = alert_metrics(conversations, threshold)
        rows.append({"threshold": threshold} | {k: m.get(k) for k in keys})
    return rows


def alert_threshold(conversations: list[dict]) -> float:
    """Chỉ gọi trên tập val."""
    labels = np.array([c["is_scam"] for c in conversations])
    if labels.all() or not labels.any():
        raise ValueError("tập val cần có cả hội thoại lừa đảo và bình thường")
    return best_threshold(labels, np.array([max(alert_scores(c)) for c in conversations]))


def budget_threshold(conversations: list[dict]) -> float:
    """Ngưỡng thấp nhất trên val mà báo nhầm không quá FALSE_ALARM_BUDGET.

    Dùng để so độ sớm công bằng: mô hình nào cũng báo sớm được nếu cho phép báo nhầm nhiều.
    """
    normal = sorted((max(alert_scores(c)) for c in conversations if not c["is_scam"]), reverse=True)
    if not normal:
        raise ValueError("tập val cần có hội thoại bình thường")
    allowed = int(len(normal) * FALSE_ALARM_BUDGET)
    return float(np.nextafter(normal[allowed], np.inf))


def evaluate(conversations: list[dict], threshold: float) -> dict:
    # Bộ công khai và cuộc gọi thật chỉ có nhãn cả cuộc nên tách riêng, không trộn vào "all"
    synthetic = [c for c in conversations if c["origin"] not in ("real", "public")]
    public = [c for c in conversations if c["origin"] == "public"]
    slices = {
        "all": synthetic,
        "vi": [c for c in synthetic if c["lang"] == "vi"],
        "en": [c for c in synthetic if c["lang"] == "en"],
        "public_vi": [c for c in public if c["lang"] == "vi"],
        "public_en": [c for c in public if c["lang"] == "en"],
        "real": [c for c in conversations if c["origin"] == "real"],
    }
    return {
        name: {
            "tactics": tactic_metrics(part),
            "risk": risk_metrics(part),
            "alert": alert_metrics(part, threshold),
        }
        for name, part in slices.items()
        if part
    }


def score_run(val: list[dict], test: list[dict]) -> dict:
    threshold, early = alert_threshold(val), budget_threshold(val)
    return {
        "threshold": threshold,
        "early_threshold": early,
        "test_early": {k: v["alert"] for k, v in evaluate(test, early).items()},
        "val": evaluate(val, threshold),
        "test": evaluate(test, threshold),
        "test_tradeoff": tradeoff(test),
    }


def compare(root: Path) -> str:
    """Bảng Markdown: trung bình ± độ lệch chuẩn theo seed, tính lại từ dự đoán đã lưu."""
    runs = defaultdict(list)
    for path in sorted(root.glob("*/metrics.json")):
        config = json.loads(path.with_name("config.json").read_text(encoding="utf-8"))
        rows = [
            json.loads(x)
            for x in path.with_name("predictions.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        key = (config["model"], config["context"], config["data"], config["data_hash"])
        key += (json.dumps(config["train"], sort_keys=True),)
        scores = score_run(*([r for r in rows if r["split"] == s] for s in ("val", "test")))
        for part, early in scores["test_early"].items():
            scores["test"][part]["early"] = early
        runs[key].append(scores["test"])

    columns = [
        ("F1 thủ đoạn", "tactics", "macro_f1"),
        ("F1 mức nguy cơ", "risk", "macro_f1"),
        ("QWK", "risk", "qwk"),
        ("Recall", "alert", "recall"),
        ("Báo động giả", "alert", "false_alarm_rate"),
        ("Cảnh báo trước yêu cầu", "alert", "before_request"),
        # Ba cột sau dùng ngưỡng giữ báo nhầm trên val không quá FALSE_ALARM_BUDGET
        ("Báo trước*", "early", "before_request"),
        ("Báo động giả*", "early", "false_alarm_rate"),
        ("Sớm mấy lượt*", "early", "median_lead"),
    ]
    lines = [
        "| Mô hình | Ngữ cảnh | Dữ liệu | Tập con | Số seed | "
        + " | ".join(c[0] for c in columns)
        + " |",
        "|---" * (len(columns) + 5) + "|",
    ]
    for (model, context, data, *_), tests in runs.items():
        for part in ("all", "vi", "en", "public_vi", "public_en", "real"):
            found = [t[part] for t in tests if part in t]
            if not found:
                continue
            cells = []
            for _, group, metric in columns:
                values = [t[group][metric] for t in found if t[group].get(metric) is not None]
                spread = f" ± {statistics.stdev(values):.3f}" if len(values) > 1 else ""
                cells.append(f"{statistics.mean(values):.3f}{spread}" if values else "-")
            lines.append(
                f"| {model} | {context} | {data} | {part} | {len(found)} | "
                + " | ".join(cells)
                + " |"
            )
    lines += ["", f"* ngưỡng chọn trên val để báo động giả không quá {FALSE_ALARM_BUDGET:.0%}"]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(compare(Path(sys.argv[1] if len(sys.argv) > 1 else "experiments/hoi-thoai")))

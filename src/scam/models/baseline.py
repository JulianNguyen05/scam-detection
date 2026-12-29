"""E0: TF-IDF + hồi quy logistic, chạy bằng CPU.

python -m scam.models.baseline --data data/processed/public-v0.jsonl
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from scam.data.dataset import by_split, conversation_text, file_hash, load_rows
from scam.models.evaluate import save_run

TRAIN = {"ngram_range": [1, 2], "min_df": 2, "max_features": 100_000, "C": 1.0}


def run(data: Path, out: Path) -> dict:
    rows = load_rows(data)
    train, val, test = (by_split(rows, s) for s in ("train", "val", "test"))
    model = make_pipeline(
        TfidfVectorizer(
            ngram_range=tuple(TRAIN["ngram_range"]),
            min_df=TRAIN["min_df"],
            max_features=TRAIN["max_features"],
            sublinear_tf=True,
        ),
        LogisticRegression(C=TRAIN["C"], max_iter=1000),
    )
    model.fit([conversation_text(r) for r in train], [r["is_scam"] for r in train])

    def score(part: list[dict]) -> np.ndarray:
        return model.predict_proba([conversation_text(r) for r in part])[:, 1]

    names = model[0].get_feature_names_out()
    order = np.argsort(model[1].coef_[0])
    # Xem mô hình dựa vào đâu, để phát hiện dấu vết nguồn dữ liệu.
    top = {"scam": names[order[::-1][:30]].tolist(), "normal": names[order[:30]].tolist()}
    config = {
        "model": "tfidf-lr",
        "seed": None,
        "data": data.stem,
        "data_hash": file_hash(data),
        "train": TRAIN,
    }
    return save_run(
        out / f"{data.stem}--tfidf-lr",
        config,
        (val, score(val)),
        (test, score(test)),
        {"top_features": top},
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("data/processed/public-v0.jsonl"))
    p.add_argument("--out", type=Path, default=Path("experiments"))
    args = p.parse_args()
    print(json.dumps(run(args.data, args.out), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

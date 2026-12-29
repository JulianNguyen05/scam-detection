"""Đọc tập JSONL và chuyển hội thoại thành văn bản cho mô hình."""

import hashlib
import json
from pathlib import Path


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def by_split(rows: list[dict], split: str) -> list[dict]:
    return [r for r in rows if r["split"] == split]


def conversation_text(row: dict) -> str:
    """Bỏ vai người nói: lúc chạy thật, bản chép lời từ ASR không có thông tin này."""
    return "\n".join(t["text"] for t in row["turns"])


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]

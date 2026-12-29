"""Chuẩn hoá văn bản và tách lượt nói."""

import re
import unicodedata

from scam.schema import Channel, Turn


def normalize(text: str) -> str:
    """Đưa về Unicode NFC và gộp khoảng trắng; giữ nguyên dấu và chữ hoa."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def split_turns(text: str, channel: Channel) -> list[Turn]:
    """Tin nhắn là một lượt; cuộc gọi có mỗi dòng là một lượt."""
    parts = [text] if channel is Channel.MESSAGE else text.splitlines()
    return [Turn(text=clean) for part in parts if (clean := normalize(part))]

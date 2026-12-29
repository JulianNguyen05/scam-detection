import unicodedata

import pytest

from scam.analyzer import summarize
from scam.schema import Channel, Risk, TurnResult
from scam.text import normalize, split_turns


def test_normalize_uses_nfc_and_keeps_diacritics():
    decomposed = unicodedata.normalize("NFD", "  Chuyển   tiền ngay ")
    assert normalize(decomposed) == "Chuyển tiền ngay"


def test_split_turns_depends_on_channel():
    text = "A lô\n\nTôi là công an"
    assert [t.text for t in split_turns(text, Channel.CALL)] == ["A lô", "Tôi là công an"]
    assert [t.text for t in split_turns(text, Channel.MESSAGE)] == ["A lô Tôi là công an"]


def test_summary_keeps_highest_risk_and_first_alert():
    risks = [Risk.SAFE, Risk.HIGH, Risk.CRITICAL, Risk.SAFE]
    result = summarize([TurnResult(index=i, text="x", risk=r) for i, r in enumerate(risks)], "t")
    assert result.overall_risk == Risk.CRITICAL
    assert result.first_alert_turn == 1


def test_summary_rejects_empty_conversation():
    with pytest.raises(ValueError):
        summarize([], "t")

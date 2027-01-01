import io
import wave

import numpy as np
import pytest

pytest.importorskip("av")

from scam.asr import SAMPLE_RATE, AudioError, load_audio, merge_clips, words_to_turns


def wav(seconds, rate=8000, channels=2):
    """Giống bản ghi điện thoại: 8 kHz, hai kênh."""
    t = np.arange(int(seconds * rate)) / rate
    tone = (np.sin(2 * np.pi * 300 * t) * 12000).astype("<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.repeat(tone, channels).tobytes())
    out.seek(0)
    return out


def test_phone_recording_becomes_16k_mono():
    audio = load_audio(wav(1.5), 10)
    assert audio.dtype == np.float32 and audio.ndim == 1
    assert audio.size == pytest.approx(1.5 * SAMPLE_RATE, abs=50)
    assert 0.2 < np.abs(audio).max() <= 1


def test_too_long_or_unreadable_audio_is_refused():
    with pytest.raises(AudioError, match="dài quá"):
        load_audio(wav(3), 2)
    with pytest.raises(AudioError, match="Không đọc được"):
        load_audio(io.BytesIO(b"day khong phai am thanh" * 50), 10)
    with pytest.raises(AudioError):
        load_audio(io.BytesIO(b""), 10)


def test_short_turns_share_a_block_and_are_split_again():
    speech = [(0.0, 2.0), (3.0, 5.0), (28.0, 31.0)]
    assert merge_clips(speech) == [{"start": 0.0, "end": 5.0}, {"start": 28.0, "end": 31.0}]
    words = [(0.5, " alo"), (1.5, " ai đấy"), (3.4, " công an"), (29.0, " chuyển tiền")]
    assert [t.text for t in words_to_turns(words, speech)] == [
        "alo ai đấy",
        "công an",
        "chuyển tiền",
    ]


def test_silent_turn_is_dropped():
    assert [t.text for t in words_to_turns([(3.5, " alo")], [(0, 2), (3, 5)])] == ["alo"]

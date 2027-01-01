"""Chép lời tệp ghi âm thành các lượt nói, chạy trên CPU bằng faster-whisper.

python -m scam.asr ghi-am.mp3
"""

import argparse
import os
import sys
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import BinaryIO

import numpy as np

from scam.schema import Language, Turn
from scam.text import normalize

SAMPLE_RATE = 16_000
DEFAULT_MODEL = "large-v3-turbo"
# Nghỉ từ nửa giây được coi là hết lượt; dài quá 20 giây thì cắt để không dồn nhiều ý vào một lượt
MIN_SILENCE_MS, MAX_TURN_SECONDS = 500, 20


def merge_clips(speech: list[tuple[float, float]], limit: float = 29) -> list[dict]:
    """Gộp các đoạn liền nhau thành khối không quá limit giây."""
    clips: list[dict] = []
    for start, end in speech:
        if clips and end - clips[-1]["start"] <= limit:
            clips[-1]["end"] = end
        else:
            clips.append({"start": start, "end": end})
    return clips


class AudioError(ValueError):
    """Tệp không dùng được; nội dung lỗi hiện thẳng cho người dùng."""


def load_audio(source: str | BinaryIO, max_seconds: float) -> np.ndarray:
    """Giải mã về mono 16 kHz, dừng ngay khi vượt thời lượng để tệp nén dài không chiếm hết RAM."""
    import av

    chunks, total = [], 0
    try:
        with av.open(source, mode="r") as container:
            resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
            for frame in container.decode(audio=0):
                for out in resampler.resample(frame):
                    chunks.append(out.to_ndarray().reshape(-1))
                    total += chunks[-1].size
                if total > max_seconds * SAMPLE_RATE:
                    raise AudioError(f"Tệp ghi âm dài quá {max_seconds / 60:g} phút")
            chunks += [out.to_ndarray().reshape(-1) for out in resampler.resample(None)]
    except (av.FFmpegError, IndexError) as e:
        raise AudioError("Không đọc được tệp này. Hãy dùng tệp âm thanh như mp3, m4a, wav") from e
    if not total:
        raise AudioError("Tệp không có âm thanh")
    return np.concatenate(chunks).astype(np.float32) / 32768


def words_to_turns(words: list[tuple[float, str]], speech: list[tuple[float, float]]) -> list[Turn]:
    """Ghép từ vào đoạn tiếng nói chứa nó; mỗi đoạn là một lượt. Thời gian tính bằng giây."""
    starts = [start for start, _ in speech]
    turns: list[list[str]] = [[] for _ in speech]
    for middle, word in words:
        turns[max(0, bisect_right(starts, middle) - 1)].append(word)
    return [Turn(text=text) for t in turns if (text := normalize("".join(t)))]


class Transcriber:
    def __init__(self, model: str):
        from faster_whisper import BatchedInferencePipeline, WhisperModel

        # model: tên của faster-whisper hoặc thư mục đã chuyển sang CTranslate2 (ví dụ PhoWhisper)
        threads = min(8, os.cpu_count() or 4)
        self.pipeline = BatchedInferencePipeline(
            WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=threads)
        )
        self.lock = Lock()

    def transcribe(self, audio: np.ndarray, lang: Language) -> list[Turn]:
        """Mỗi đoạn nói liền mạch thành một lượt. Không phân biệt được ai đang nói.

        Whisper luôn xử lý từng khối 30 giây, nên các lượt ngắn được gộp chung một khối rồi
        mới tách lại theo thời điểm của từng từ; chép riêng từng lượt chậm hơn nhiều lần.
        """
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        options = VadOptions(
            min_silence_duration_ms=MIN_SILENCE_MS, max_speech_duration_s=MAX_TURN_SECONDS
        )
        speech = [
            (s["start"] / SAMPLE_RATE, s["end"] / SAMPLE_RATE)
            for s in get_speech_timestamps(audio, options)
        ]
        if not speech:
            return []
        with self.lock:
            segments, _ = self.pipeline.transcribe(
                audio,
                language=lang.value,
                task="transcribe",
                vad_filter=False,
                clip_timestamps=merge_clips(speech),
                word_timestamps=True,
                condition_on_previous_text=False,
                batch_size=4,
            )
            words = [((w.start + w.end) / 2, w.word) for s in segments for w in s.words]
        return words_to_turns(words, speech)


@lru_cache(maxsize=1)
def load_transcriber(model: str) -> Transcriber:
    """Chỉ nạp khi có người dùng tới vì mô hình chiếm khoảng 1 GB bộ nhớ."""
    return Transcriber(model)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("audio", type=Path)
    p.add_argument("--lang", type=Language, choices=list(Language), default=Language.VI)
    p.add_argument("--model", default=DEFAULT_MODEL)
    args = p.parse_args()
    for turn in load_transcriber(args.model).transcribe(
        load_audio(str(args.audio), 3600), args.lang
    ):
        print(turn.text)


if __name__ == "__main__":
    main()

import pytest
from app import main
from app.config import settings
from app.main import app
from fastapi.testclient import TestClient

from scam.analyzer import summarize
from scam.asr import AudioError
from scam.schema import Risk, Turn, TurnResult


class FakeAnalyzer:
    def analyze(self, turns):
        return summarize(
            [TurnResult(index=i, text=t.text, risk=Risk.HIGH) for i, t in enumerate(turns)], "fake"
        )


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "run_dir", tmp_path)  # máy có sẵn mô hình cũng không nạp
    with TestClient(app) as c:
        yield c


def test_without_model_api_reports_not_ready(client):
    health = client.get("/api/health").json()
    assert health["status"] == "ok" and health["model_ready"] is False
    assert client.post("/api/analyze/text", json={"text": "xin chào"}).status_code == 503


def test_analyze_call_splits_lines(client):
    client.app.state.analyzer = FakeAnalyzer()
    r = client.post("/api/analyze/text", json={"text": "một\nhai", "channel": "call"})
    assert r.status_code == 200
    assert [t["text"] for t in r.json()["turns"]] == ["một", "hai"]
    assert r.json()["first_alert_turn"] == 0


def test_too_many_turns_are_rejected(client):
    client.app.state.analyzer = FakeAnalyzer()
    body = {"text": "a\n" * (settings.max_turns + 1), "channel": "call"}
    assert client.post("/api/analyze/text", json=body).status_code == 422


@pytest.mark.parametrize("text", ["", "   ", "a" * 20_001])
def test_invalid_text_is_rejected(client, text):
    client.app.state.analyzer = FakeAnalyzer()
    assert client.post("/api/analyze/text", json={"text": text}).status_code == 422


@pytest.fixture
def audio_client(client, monkeypatch):
    """Thay phần chép lời để không phải tải mô hình."""

    class FakeTranscriber:
        def transcribe(self, audio, lang):
            return [Turn(text=x) for x in audio]

    client.app.state.analyzer = FakeAnalyzer()
    monkeypatch.setattr(main, "find_spec", lambda name: object())
    monkeypatch.setattr(main, "load_transcriber", lambda model: FakeTranscriber())
    return client


def post_audio(client):
    return client.post("/api/analyze/audio", files={"file": ("a.mp3", b"abc")}, data={"lang": "vi"})


def test_audio_goes_through_the_same_analysis(audio_client, monkeypatch):
    monkeypatch.setattr(main, "load_audio", lambda f, s: ["alo", "chuyển tiền"])
    r = post_audio(audio_client)
    assert r.status_code == 200
    assert [t["text"] for t in r.json()["turns"]] == ["alo", "chuyển tiền"]


def test_audio_problems_are_explained(audio_client, monkeypatch):
    def broken(f, s):
        raise AudioError("Không đọc được tệp này")

    monkeypatch.setattr(main, "load_audio", broken)
    assert post_audio(audio_client).json()["detail"] == "Không đọc được tệp này"
    monkeypatch.setattr(main, "load_audio", lambda f, s: [])
    assert post_audio(audio_client).status_code == 422
    monkeypatch.setattr(settings, "max_audio_mb", 0)
    assert post_audio(audio_client).status_code == 413

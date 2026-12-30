import pytest
from app.config import settings
from app.main import app
from fastapi.testclient import TestClient

from scam.analyzer import summarize
from scam.schema import Risk, TurnResult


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
    assert client.get("/api/health").json() == {"status": "ok", "model_ready": False}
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

import pytest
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
def client():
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


@pytest.mark.parametrize("text", ["", "   ", "a" * 20_001])
def test_invalid_text_is_rejected(client, text):
    client.app.state.analyzer = FakeAnalyzer()
    assert client.post("/api/analyze/text", json={"text": text}).status_code == 422

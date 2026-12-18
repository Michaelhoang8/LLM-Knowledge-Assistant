import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import app.main as main  # noqa: E402

client = TestClient(main.app)


def test_health():
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["sections"] > 900


def test_ask_without_key_returns_quotes_only(monkeypatch):
    monkeypatch.setattr(main, "writer", None)
    r = client.post("/api/ask", json={"question": "How much paid parental leave do I get?"}).json()
    assert r["covered"] and r["quotes"] and r["written"] is None


def test_off_topic_never_calls_the_model(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "writer", lambda m: calls.append(m) or "x [1]")
    r = client.post("/api/ask", json={"question": "How do I bake sourdough bread?"}).json()
    assert r["covered"] is False and calls == []


def test_invalid_citations_are_removed(monkeypatch):
    monkeypatch.setattr(main, "writer", lambda m: "You get 12 weeks [1] of paid leave [9].")
    r = client.post("/api/ask", json={"question": "How much paid parental leave do I get?"}).json()
    assert r["written"]["text"] == "You get 12 weeks [1] of paid leave ."
    assert r["written"]["citations"] == [1]


def test_model_can_decline(monkeypatch):
    monkeypatch.setattr(main, "writer", lambda m: "NOT_COVERED")
    r = client.post("/api/ask", json={"question": "How much paid parental leave do I get?"}).json()
    assert r["written"]["declined"] is True


def test_sources_sent_to_model_are_numbered(monkeypatch):
    seen = {}
    monkeypatch.setattr(main, "writer", lambda m: seen.setdefault("m", m) and "ok [1]")
    client.post("/api/ask", json={"question": "How much paid parental leave do I get?"})
    assert "[1] " in seen["m"][1]["content"] and "[5] " in seen["m"][1]["content"]

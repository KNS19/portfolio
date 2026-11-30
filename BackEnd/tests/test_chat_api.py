import json

import pytest

from app import main
from app.ratelimit import RateLimiter
from tests.fakes import FakeIndex, FakeLLM, classifier


@pytest.fixture(autouse=True)
def fresh_limiter(monkeypatch):
    monkeypatch.setattr(main, "limiter", RateLimiter(100, 1000))
    monkeypatch.setattr(main.intent, "classify", classifier("projects"))


def use_llm(monkeypatch, llm=None):
    llm = llm or FakeLLM("hi")
    monkeypatch.setattr(main, "get_deps", lambda: (llm, FakeIndex()))
    return llm


def events(resp):
    return [json.loads(line[6:]) for line in resp.text.split("\n\n") if line.startswith("data: ")]


def msgs(*pairs):
    return [{"role": r, "content": c} for r, c in pairs]


def test_chat_streams(client, monkeypatch):
    use_llm(monkeypatch)
    r = client.post("/api/chat", json={"messages": msgs(("user", "hello"))})
    assert r.headers["content-type"].startswith("text/event-stream")
    assert [e["type"] for e in events(r)][-2:] == ["text", "done"]


def test_chat_rejects_assistant_first(client):
    assert client.post("/api/chat", json={"messages": msgs(("assistant", "x"), ("user", "y"))}).status_code == 422


def test_chat_rejects_long_message(client):
    assert client.post("/api/chat", json={"messages": msgs(("user", "x" * 2001))}).status_code == 422


def test_chat_rejects_too_many(client):
    assert client.post("/api/chat", json={"messages": msgs(*[("user", "x")] * 21)}).status_code == 422


def test_chat_rejects_non_string_content(client):
    assert client.post("/api/chat", json={"messages": [{"role": "user", "content": [{"type": "text"}]}]}).status_code == 422


def test_chat_rate_limited(client, monkeypatch):
    monkeypatch.setattr(main, "limiter", RateLimiter(0, 1000))
    called = []
    monkeypatch.setattr(main, "get_deps", lambda: called.append(1))
    ev = events(client.post("/api/chat", json={"messages": msgs(("user", "hi"))}))
    assert ev[0]["type"] == "error" and called == []


def test_chat_no_gemini_key(client, monkeypatch):
    monkeypatch.setattr(main.settings, "gemini_api_keys", [])
    monkeypatch.setattr(main, "_llm", None)
    ev = events(client.post("/api/chat", json={"messages": msgs(("user", "hi"))}))
    assert [e["type"] for e in ev] == ["error", "done"]
    assert "not configured" in ev[0]["message"]


def test_chat_accepts_long_assistant_answer_in_history(client, monkeypatch):
    use_llm(monkeypatch)
    r = client.post("/api/chat", json={"messages": msgs(("user", "q"), ("assistant", "a" * 2500), ("user", "follow-up"))})
    assert r.status_code == 200


def test_chat_rejects_huge_total_payload(client):
    many = []
    for _ in range(9):
        many += [("user", "q"), ("assistant", "a" * 9000)]
    many.append(("user", "q"))
    assert client.post("/api/chat", json={"messages": msgs(*many)}).status_code == 422


def test_warm_reports_classifier_state(client, monkeypatch):
    assert client.get("/api/warm").json() == {"classifier": True}
    monkeypatch.setattr(main.intent, "classify", classifier(None, 0.0))
    assert client.get("/api/warm").json() == {"classifier": False}

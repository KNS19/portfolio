import asyncio

import httpx
import pytest

from app import github


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    github._cache.clear()
    monkeypatch.setattr(github, "_username", lambda: "me")


def run(coro):
    return asyncio.run(coro)


def repo(name, stars=0, fork=False, archived=False, updated="2026-01-01T00:00:00Z"):
    return {"name": name, "description": "d", "language": "Python", "stargazers_count": stars,
            "html_url": f"https://github.com/me/{name}", "updated_at": updated, "topics": [],
            "fork": fork, "archived": archived}


def transport_json(payload, status=200, calls=None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        return httpx.Response(status, json=payload)
    return httpx.MockTransport(handler)


def test_filters_forks_and_archived():
    t = transport_json([repo("keep"), repo("f", fork=True), repo("a", archived=True)])
    assert [r["name"] for r in run(github.list_repos(transport=t))] == ["keep"]


def test_sorted_by_stars():
    t = transport_json([repo("low", 1), repo("high", 9)])
    assert [r["name"] for r in run(github.list_repos(transport=t))] == ["high", "low"]


def test_http_403_returns_empty():
    assert run(github.list_repos(transport=transport_json({"message": "rate limited"}, 403))) == []


def test_network_error_returns_empty():
    def boom(request):
        raise httpx.ConnectError("down")
    assert run(github.list_repos(transport=httpx.MockTransport(boom))) == []


def test_empty_username_returns_empty(monkeypatch):
    monkeypatch.setattr(github, "_username", lambda: "")
    calls = []
    assert run(github.list_repos(transport=transport_json([], calls=calls))) == []
    assert calls == []


def test_readme_invalid_name():
    assert run(github.get_readme("../x")) == "invalid repo name"


def test_readme_truncates():
    t = httpx.MockTransport(lambda r: httpx.Response(200, text="x" * 10000))
    out = run(github.get_readme("proj", transport=t))
    assert len(out) <= 6020 and out.endswith("(truncated)")


def test_repos_endpoint(client, monkeypatch):
    async def fake(transport=None):
        return [{"name": "x"}]
    monkeypatch.setattr(github, "list_repos", fake)
    assert client.get("/api/repos").json() == [{"name": "x"}]


def test_malformed_payload_returns_empty():
    assert run(github.list_repos(transport=transport_json([{"foo": 1}]))) == []
    github._cache.clear()
    assert run(github.list_repos(transport=transport_json({"not": "a list"}))) == []


def test_profile_readme_repo_is_hidden():
    t = transport_json([repo("me"), repo("real-project")])
    assert [r["name"] for r in run(github.list_repos(transport=t))] == ["real-project"]

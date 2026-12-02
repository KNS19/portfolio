import time
from uuid import uuid4

import pytest

from app import auth, main, profile
from app.config import settings
from tests.test_store import JSON_DOC, FakeStore


@pytest.fixture
def store(monkeypatch):
    monkeypatch.setattr(settings, "session_secret", "test-secret")
    s = FakeStore(dict(JSON_DOC))
    profile.set_store(s)
    yield s
    profile.set_store(None)


@pytest.fixture
def admin(client, store):
    client.cookies.set(auth.COOKIE, auth.sign("kns19", time.time()))
    return client


def test_put_requires_login(client, store):
    assert client.put("/api/admin/profile", json={"doc": JSON_DOC, "version": 1}).status_code == 401


def test_visit_routes_use_verified_owner_session(client, store, monkeypatch):
    records = []
    monkeypatch.setattr(store, "record_visitor", lambda browser_id, excluded: records.append((browser_id, excluded)), raising=False)
    monkeypatch.setattr(store, "visitor_count", lambda: 7, raising=False)
    browser_id = uuid4()
    body = {"browser_id": str(browser_id)}
    assert client.get("/api/admin/visits").status_code == 401
    assert client.post("/api/visits", json={"browser_id": "invalid"}).status_code == 422
    assert client.post("/api/visits", json=body).status_code == 204
    client.cookies.set(auth.COOKIE, auth.sign("kns19", time.time()))
    assert client.post("/api/visits", json=body).status_code == 204
    assert records == [(browser_id, False), (browser_id, True)]
    assert client.get("/api/admin/visits").json() == {"total": 7}


def test_get_returns_doc_and_version(admin):
    r = admin.get("/api/admin/profile").json()
    assert r["version"] == 1 and r["doc"]["name"] == JSON_DOC["name"]


def test_put_saves_and_bumps_version(admin, store):
    doc = {**JSON_DOC, "title": {"th": "ใหม่", "en": "New"}}
    r = admin.put("/api/admin/profile", json={"doc": doc, "version": 1})
    assert r.status_code == 200 and r.json() == {"version": 2}
    assert store.doc["title"]["en"] == "New"


def test_put_stale_version_409(admin, store):
    admin.put("/api/admin/profile", json={"doc": JSON_DOC, "version": 1})
    r = admin.put("/api/admin/profile", json={"doc": {**JSON_DOC, "title": "x"}, "version": 1})
    assert r.status_code == 409 and store.doc["title"] != "x"


@pytest.mark.parametrize("bad", [
    {k: v for k, v in JSON_DOC.items() if k != "projects"},
    {**JSON_DOC, "projects": "not a list"},
    {**JSON_DOC, "about": "x" * 6000},
])
def test_put_bad_shape_422(admin, bad):
    assert admin.put("/api/admin/profile", json={"doc": bad, "version": 1}).status_code == 422


def test_put_503_without_store(client, monkeypatch):
    monkeypatch.setattr(settings, "session_secret", "test-secret")
    profile.set_store(None)
    client.cookies.set(auth.COOKIE, auth.sign("kns19", time.time()))
    assert client.put("/api/admin/profile", json={"doc": JSON_DOC, "version": 1}).status_code == 503


def test_index_rebuilt_after_version_change(store, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_keys", ["k"])
    monkeypatch.setattr(main, "_llm", None)
    first = main.get_deps()[1]
    assert main.get_deps()[1] is first
    store.write({**JSON_DOC, "title": "changed"}, 1, "kns19")
    monkeypatch.setattr(profile, "_checked_at", float("-inf"))
    second = main.get_deps()[1]
    assert second is not first and second.profile["title"] == "changed"


def test_reset_loads_profile_json(admin, store):
    store.write({**JSON_DOC, "title": "edited"}, 1, "kns19")
    r = admin.post("/api/admin/reset", json={"version": 2})
    assert r.status_code == 200 and r.json() == {"version": 3}
    assert store.doc == JSON_DOC


def test_reset_stale_version_409(admin, store):
    assert admin.post("/api/admin/reset", json={"version": 9}).status_code == 409

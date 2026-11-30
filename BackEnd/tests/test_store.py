import json

import pytest

from app import profile
from app.config import settings
from app.store import VersionConflict

JSON_DOC = json.loads(settings.profile_path.read_text(encoding="utf-8"))


class FakeStore:
    def __init__(self, doc=None):
        self.doc, self.ver, self.fail, self.version_calls = doc, (1 if doc else 0), False, 0

    def _check(self):
        if self.fail:
            raise OSError("db down")

    def seed(self, doc):
        self._check()
        if self.doc is None:
            self.doc, self.ver = doc, 1

    def version(self):
        self._check()
        self.version_calls += 1
        return self.ver or None

    def read(self):
        self._check()
        return (self.doc, self.ver) if self.doc is not None else None

    def write(self, doc, expected, user):
        self._check()
        if expected != self.ver:
            raise VersionConflict()
        self.doc, self.ver = doc, self.ver + 1
        return self.ver


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(profile.time, "monotonic", lambda: now[0])
    yield now
    profile.set_store(None)


def test_no_store_uses_json(clock):
    profile.set_store(None)
    assert profile.load_profile()["name"] == JSON_DOC["name"]


def test_seeds_from_json_when_empty(clock):
    s = FakeStore()
    profile.set_store(s)
    assert profile.load_profile()["name"] == JSON_DOC["name"]
    assert s.doc is not None and profile.current_version() == 1


def test_reloads_after_version_change(clock):
    s = FakeStore({**JSON_DOC, "title": "old"})
    profile.set_store(s)
    assert profile.load_profile()["title"] == "old"
    s.write({**JSON_DOC, "title": "new"}, 1, "kns19")
    clock[0] += 11
    assert profile.load_profile()["title"] == "new"
    assert profile.current_version() == 2


def test_no_recheck_within_10s(clock):
    s = FakeStore(dict(JSON_DOC))
    profile.set_store(s)
    profile.load_profile()
    calls = s.version_calls
    clock[0] += 5
    profile.load_profile()
    assert s.version_calls == calls


def test_db_down_keeps_last_good(clock):
    s = FakeStore({**JSON_DOC, "title": "from db"})
    profile.set_store(s)
    profile.load_profile()
    s.fail = True
    clock[0] += 11
    assert profile.load_profile()["title"] == "from db"

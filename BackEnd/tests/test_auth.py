import httpx
import pytest

from app import auth
from app.config import settings


@pytest.fixture(autouse=True)
def secrets(monkeypatch):
    monkeypatch.setattr(settings, "session_secret", "test-secret")
    monkeypatch.setattr(settings, "github_client_id", "cid")
    monkeypatch.setattr(settings, "github_client_secret", "csecret")
    monkeypatch.setattr(settings, "admin_users", ["kns19", "kns47"])


def github(login):
    def handler(req: httpx.Request):
        if req.url.path == "/login/oauth/access_token":
            return httpx.Response(200, json={"access_token": "tok"})
        return httpx.Response(200, json={"login": login})

    return httpx.MockTransport(handler)


def test_sign_verify_roundtrip():
    assert auth.verify(auth.sign("kns19", 100.0), 200.0) == "kns19"


def test_tampered_rejected():
    tok = auth.sign("kns19", 100.0)
    assert auth.verify(tok.replace("kns19", "kns47"), 200.0) is None
    assert auth.verify(tok[:-2] + "xx", 200.0) is None
    assert auth.verify("garbage", 200.0) is None


def test_expired_rejected():
    assert auth.verify(auth.sign("kns19", 0.0), auth.SESSION_SECONDS + 1) is None


def test_callback_rejects_bad_state(client):
    client.cookies.set("oauth_state", "abc")
    r = client.get("/api/auth/callback?code=x&state=zzz", follow_redirects=False)
    assert r.status_code == 400


def test_callback_rejects_non_admin(client, monkeypatch):
    monkeypatch.setattr(auth, "_transport", github("someone"))
    client.cookies.set("oauth_state", "abc")
    r = client.get("/api/auth/callback?code=x&state=abc", follow_redirects=False)
    assert r.status_code == 403
    assert auth.COOKIE not in r.cookies


def test_callback_admin_case_insensitive(client, monkeypatch):
    monkeypatch.setattr(auth, "_transport", github("KNS19"))
    client.cookies.set("oauth_state", "abc")
    r = client.get("/api/auth/callback?code=x&state=abc", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/admin"
    assert auth.COOKIE in r.cookies
    client.cookies.set(auth.COOKIE, r.cookies[auth.COOKIE])
    assert client.get("/api/auth/me").json() == {"login": "kns19"}


def test_me_401_without_cookie(client):
    assert client.get("/api/auth/me").status_code == 401


def test_session_key_derived_from_client_secret(monkeypatch):
    monkeypatch.setattr(settings, "session_secret", "")
    tok = auth.sign("kns19", 100.0)
    assert auth.verify(tok, 200.0) == "kns19"
    monkeypatch.setattr(settings, "github_client_secret", "other")
    assert auth.verify(tok, 200.0) is None

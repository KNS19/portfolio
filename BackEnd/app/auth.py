"""GitHub sign-in for the admin page: OAuth code flow plus an HMAC-signed session cookie."""
import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from .config import settings

COOKIE = "admin_session"
SESSION_SECONDS = 8 * 3600
router = APIRouter()
_transport = None  # tests swap in an httpx.MockTransport


def _key() -> bytes:
    if settings.session_secret:
        return settings.session_secret.encode()
    if settings.github_client_secret:  # no SESSION_SECRET set: derive one from the OAuth secret
        return hashlib.sha256(b"admin-session:" + settings.github_client_secret.encode()).digest()
    raise HTTPException(503, "admin login is not configured")


def _mac(msg: str) -> str:
    d = hmac.new(_key(), msg.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(d).decode().rstrip("=")


def sign(login: str, now: float) -> str:
    msg = f"{login}.{int(now + SESSION_SECONDS)}"
    return f"{msg}.{_mac(msg)}"


def verify(token: str, now: float) -> str | None:
    try:
        login, exp, mac = token.rsplit(".", 2)
        if not hmac.compare_digest(mac, _mac(f"{login}.{exp}")) or now > int(exp):
            return None
    except (ValueError, AttributeError):
        return None
    return login if login in settings.admin_users else None


def require_admin(request: Request) -> str:
    login = verify(request.cookies.get(COOKIE, ""), time.time())
    if not login:
        raise HTTPException(401, "sign in required")
    return login


def _cookie(resp, name, value, max_age):
    resp.set_cookie(name, value, max_age=max_age, httponly=True, secure=True, samesite="lax", path="/")


@router.get("/api/auth/login")
def login():
    if not settings.github_client_id:
        raise HTTPException(503, "admin login is not configured")
    state = secrets.token_urlsafe(24)
    q = urlencode({"client_id": settings.github_client_id, "state": state, "scope": "read:user"})
    resp = RedirectResponse(f"https://github.com/login/oauth/authorize?{q}")
    _cookie(resp, "oauth_state", state, 600)
    return resp


@router.get("/api/auth/callback")
async def callback(request: Request, code: str = "", state: str = ""):
    expected = request.cookies.get("oauth_state", "")
    if not code or not expected or not hmac.compare_digest(state, expected):
        raise HTTPException(400, "bad login state, try again")
    try:
        async with httpx.AsyncClient(transport=_transport, timeout=10) as c:
            r = await c.post(
                "https://github.com/login/oauth/access_token",
                data={"client_id": settings.github_client_id, "client_secret": settings.github_client_secret, "code": code},
                headers={"Accept": "application/json"},
            )
            token = r.json().get("access_token")
            if not token:
                raise HTTPException(400, "GitHub did not return a token")
            u = await c.get("https://api.github.com/user", headers={"Authorization": f"Bearer {token}"})
            gh_login = str(u.json().get("login", "")).lower()
    except (httpx.HTTPError, ValueError) as e:
        raise HTTPException(502, "could not reach GitHub") from e
    if gh_login not in settings.admin_users:
        raise HTTPException(403, f"{gh_login or 'this account'} is not allowed to edit")
    resp = RedirectResponse("/admin", status_code=302)
    _cookie(resp, COOKIE, sign(gh_login, time.time()), SESSION_SECONDS)
    resp.delete_cookie("oauth_state", path="/")
    return resp


@router.get("/api/auth/me")
def me(request: Request):
    return {"login": require_admin(request)}


@router.post("/api/auth/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp

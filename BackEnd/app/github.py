import re
import time

import httpx

from .config import settings
from .profile import load_profile

CACHE_TTL = 600
README_LIMIT = 6000
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_cache: dict[str, tuple[float, object]] = {}


def _username() -> str:
    return (load_profile().get("contact") or {}).get("github", "").strip()


def _client(transport=None) -> httpx.AsyncClient:
    headers = {"Accept": "application/vnd.github+json"}
    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"
    return httpx.AsyncClient(base_url="https://api.github.com", headers=headers, timeout=8, transport=transport)


async def list_repos(transport=None) -> list[dict]:
    user = _username()
    if not user:
        return []
    hit = _cache.get("repos")
    if hit and time.monotonic() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        async with _client(transport) as c:
            r = await c.get(f"/users/{user}/repos", params={"per_page": 100, "sort": "updated"})
        if r.status_code != 200:
            return []
        raw = r.json()
        repos = [
            {"name": x["name"], "description": x.get("description") or "", "language": x.get("language"),
             "stars": x.get("stargazers_count", 0), "url": x["html_url"], "updated_at": x.get("updated_at", ""),
             "topics": x.get("topics", [])}
            # skip forks, archived repos and the special <user>/<user> profile-README repo
            for x in raw if not x.get("fork") and not x.get("archived") and x["name"].lower() != user.lower()
        ]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return []
    repos.sort(key=lambda x: x["updated_at"], reverse=True)
    repos.sort(key=lambda x: x["stars"], reverse=True)  # stable: stars desc, then newest
    _cache["repos"] = (time.monotonic(), repos)
    return repos


async def get_readme(repo: str, transport=None) -> str:
    if not isinstance(repo, str) or not _REPO_RE.match(repo) or ".." in repo:
        return "invalid repo name"
    user = _username()
    if not user:
        return "README not available"
    try:
        async with _client(transport) as c:
            r = await c.get(f"/repos/{user}/{repo}/readme", headers={"Accept": "application/vnd.github.raw"})
        if r.status_code != 200:
            return "README not available"
        text = r.text
    except httpx.HTTPError:
        return "README not available"
    return text if len(text) <= README_LIMIT else text[:README_LIMIT] + "\n…(truncated)"

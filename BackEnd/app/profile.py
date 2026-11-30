import json
import logging
import time

from .config import settings

SECTIONS = ("about", "skills", "experience", "education", "projects", "contact")
RECHECK_SECONDS = 10
log = logging.getLogger(__name__)

_store = None
_doc: dict | None = None
_version = 0
_checked_at = float("-inf")


def _json_profile() -> dict:
    try:
        return json.loads(settings.profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RuntimeError(f"profile.json invalid: {e}") from e


def set_store(store) -> None:
    """Use `store` (or None for profile.json only) and forget the cached doc."""
    global _store, _doc, _version, _checked_at
    _store, _doc, _version, _checked_at = store, None, 0, float("-inf")


def get_store():
    return _store


def load_profile() -> dict:
    """The current profile: from the store when one is set, re-checking its version every 10 s."""
    global _doc, _version, _checked_at
    if _store is None:
        if _doc is None:
            _doc = _json_profile()
        return _doc
    now = time.monotonic()
    if _doc is not None and now - _checked_at < RECHECK_SECONDS:
        return _doc
    _checked_at = now
    try:
        if _store.version() is None:
            _store.seed(_json_profile())
        if _store.version() != _version or _doc is None:
            _doc, _version = _store.read()
    except Exception as e:  # any DB failure: keep serving what we have
        log.warning("profile store unavailable: %s", e)
        if _doc is None:
            _doc = _json_profile()
    return _doc


def current_version() -> int:
    return _version


def pick(value, lang: str) -> str:
    """Resolve a {"th","en"} field to one language, falling back to the other."""
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    other = "en" if lang == "th" else "th"
    return value.get(lang) or value.get(other) or ""


def _resolve(node, lang: str):
    if isinstance(node, dict) and set(node) <= {"th", "en"} and node:
        return pick(node, lang)
    if isinstance(node, dict):
        return {k: _resolve(v, lang) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve(v, lang) for v in node]
    return node


def get_section(section: str, lang: str) -> str:
    if section not in SECTIONS:
        return f"unknown section: {section}"
    profile = load_profile()
    return json.dumps(_resolve(profile.get(section), lang), ensure_ascii=False)

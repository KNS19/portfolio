import json
from functools import lru_cache

from .config import settings

SECTIONS = ("about", "skills", "experience", "education", "projects", "contact")


@lru_cache(maxsize=1)
def load_profile() -> dict:
    try:
        return json.loads(settings.profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RuntimeError(f"profile.json invalid: {e}") from e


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

"""Retrieval over the profile: one chunk per project / skill group / job / degree, ranked by embedding cosine."""
import json
import math

from .profile import _resolve

MIN_IN_SECTION = 0.3  # below this the classifier probably picked the wrong section


def chunks(profile: dict, lang: str) -> list[dict]:
    out = []
    for section in ("about", "skills", "experience", "education", "projects", "contact"):
        value = _resolve(profile.get(section), lang)
        items = value if isinstance(value, list) else [value]
        for item in items:
            if isinstance(item, dict):  # empty fields ("link": "") make the LLM invent links
                item = {k: v for k, v in item.items() if v not in ("", [], None)}
            if item:
                text = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
                out.append({"section": section, "text": text})
    return out


def _cos(a, b):
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


class Index:
    def __init__(self, embed_fn, profile: dict):
        self.embed, self.profile = embed_fn, profile
        self._docs: dict[str, list[tuple[dict, list[float]]]] = {}

    def _for(self, lang: str):
        if lang not in self._docs:  # shortcut: in-memory, rebuilt per process (fine for ~30 chunks)
            cs = chunks(self.profile, lang)
            self._docs[lang] = list(zip(cs, self.embed([c["text"] for c in cs])))
        return self._docs[lang]

    def search(self, query: str, section: str | None, lang: str, k: int = 3) -> list[dict]:
        docs = self._for(lang)
        [q] = self.embed([query], query=True)
        scored = sorted(((_cos(q, v), c) for c, v in docs), key=lambda x: -x[0])
        if section:
            inside = [x for x in scored if x[1]["section"] == section]
            if inside and inside[0][0] >= MIN_IN_SECTION:
                scored = inside
        return [c for _, c in scored[:k]]

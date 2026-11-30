"""Gemini access with key/model rotation (same scheme as the Sun Ha Eat bot)."""
import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types

log = logging.getLogger(__name__)
EMBED_DIM = 768


class QuotaExhausted(Exception):
    """Every key/model pair is out of quota right now."""


def _is_quota(e: Exception) -> bool:
    return getattr(e, "code", None) == 429 or "RESOURCE_EXHAUSTED" in str(e)


def _seconds_to_pacific_midnight() -> float:
    # Gemini free-tier daily quotas reset at midnight Pacific time
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (nxt - now).total_seconds()


class KeyRotator:
    """Try key1 with each model in turn, then key2, and so on.

    A pair that hits its quota is skipped until the quota should reset:
    about a minute for per-minute limits, until midnight Pacific for daily ones.
    """

    def __init__(self, keys: list[str], models: list[str], client_factory=None, clock=time.monotonic):
        self.keys = keys
        self.slots = [(k, m) for k in keys for m in models]
        self.blocked: dict[tuple[str, str], float] = {}
        self.clock = clock
        self._factory = client_factory or (lambda key: genai.Client(api_key=key))
        self._clients: dict[str, object] = {}

    def _client(self, key: str):
        if key not in self._clients:
            self._clients[key] = self._factory(key)
        return self._clients[key]

    def call(self, fn):
        """fn(client, model) -> result."""
        for slot in self.slots:
            if self.blocked.get(slot, 0) > self.clock():
                continue
            key, model = slot
            try:
                return fn(self._client(key), model)
            except Exception as e:
                if getattr(e, "code", None) == 404:  # model name not available for this key
                    self.blocked[slot] = float("inf")
                    log.error("model %s not found for key #%d, skipping it", model, self.keys.index(key) + 1)
                    continue
                if not _is_quota(e):
                    raise
                daily = "PerDay" in str(e)
                self.blocked[slot] = self.clock() + (_seconds_to_pacific_midnight() if daily else 60)
                log.warning("quota hit on key #%d, model %s (%s)", self.keys.index(key) + 1, model,
                            "daily" if daily else "per-minute")
        raise QuotaExhausted("all Gemini keys and models are out of quota")


class Gemini:
    def __init__(self, keys: list[str], models: list[str], embed_model: str):
        self.chat = KeyRotator(keys, models)
        self.embedder = KeyRotator(keys, [embed_model])

    def embed(self, texts: list[str], query: bool = False) -> list[list[float]]:
        out = []
        for i in range(0, len(texts), 100):  # API batch limit
            batch = texts[i:i + 100]
            res = self.embedder.call(lambda client, model: client.models.embed_content(
                model=model, contents=batch,
                config=types.EmbedContentConfig(output_dimensionality=EMBED_DIM,
                                                task_type="RETRIEVAL_QUERY" if query else "RETRIEVAL_DOCUMENT"),
            ))
            out.extend(e.values for e in res.embeddings)
        return out

    def generate(self, system: str, prompt: str) -> str:
        res = self.chat.call(lambda client, model: client.models.generate_content(
            model=model, contents=prompt,
            config=types.GenerateContentConfig(system_instruction=system, temperature=0.4),
        ))
        return (res.text or "").strip()

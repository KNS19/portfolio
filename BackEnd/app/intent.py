"""Client for the self-trained intent classifier (Hugging Face Space)."""
import logging

import httpx

from .config import settings

log = logging.getLogger(__name__)
LABELS = ("about", "skills", "experience", "education", "projects", "contact", "greeting", "off_topic")
TIMEOUT = 3.0  # a sleeping Space takes ~1 min to wake: give up and search everything instead


async def classify(text: str, url: str | None = None, transport=None) -> tuple[str | None, float]:
    """(label, score), or (None, 0.0) when the classifier is unset, down, slow or returns junk."""
    url = settings.classifier_url if url is None else url
    if not url:
        return None, 0.0
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as c:
            r = await c.post(url, json={"text": text[:300]})
            r.raise_for_status()
            data = r.json()
        label, score = data.get("label"), data.get("score")
        if label in LABELS and isinstance(score, (int, float)):
            return label, float(score)
    except (httpx.HTTPError, ValueError, AttributeError) as e:
        log.warning("classifier unavailable: %s", e)
    return None, 0.0

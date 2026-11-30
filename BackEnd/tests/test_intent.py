import asyncio

import httpx

from app.intent import LABELS, classify


def run(handler, url="http://clf/classify"):
    return asyncio.run(classify("hello", url=url, transport=httpx.MockTransport(handler)))


def test_returns_label_and_score():
    assert run(lambda r: httpx.Response(200, json={"label": "projects", "score": 0.93})) == ("projects", 0.93)


def test_failures_return_none():
    def timeout(r):
        raise httpx.ReadTimeout("slow")

    assert run(timeout) == (None, 0.0)
    assert run(lambda r: httpx.Response(500)) == (None, 0.0)
    assert run(lambda r: httpx.Response(200, text="not json")) == (None, 0.0)
    assert run(lambda r: httpx.Response(200, json={"label": "weather", "score": 0.99})) == (None, 0.0)
    assert run(lambda r: httpx.Response(200, json={"label": "skills", "score": "high"})) == (None, 0.0)


def test_no_url_skips_the_call():
    def boom(r):
        raise AssertionError("should not be called")

    assert run(boom, url="") == (None, 0.0)


def test_labels_cover_profile_sections():
    from app.profile import SECTIONS
    assert set(SECTIONS) <= set(LABELS) and {"greeting", "off_topic"} <= set(LABELS)

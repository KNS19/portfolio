import json

from app.profile import get_section, pick


def test_pick_falls_back_to_other_language():
    assert pick({"th": "", "en": "Hi"}, "th") == "Hi"
    assert pick({"th": "สวัสดี", "en": "Hi"}, "th") == "สวัสดี"
    assert pick("plain", "en") == "plain"
    assert pick({}, "en") == ""


def test_get_section_unknown():
    assert get_section("nope", "en").startswith("unknown section")


def test_get_section_resolves_language():
    data = json.loads(get_section("about", "en"))
    assert isinstance(data, str) and data


def test_profile_endpoint(client):
    r = client.get("/api/profile")
    assert r.status_code == 200
    assert "contact" in r.json()

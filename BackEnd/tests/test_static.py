import importlib

from fastapi.testclient import TestClient


def test_serves_built_frontend(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<!doctype html><title>ok</title>", encoding="utf-8")
    from app import config, main
    monkeypatch.setattr(config.settings, "frontend_dist", tmp_path)
    importlib.reload(main)
    c = TestClient(main.app)
    r = c.get("/")
    assert r.status_code == 200 and "<title>ok</title>" in r.text
    assert "contact" in c.get("/api/profile").json()
    monkeypatch.undo()
    importlib.reload(main)

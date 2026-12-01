import json
from app import main
from app import document_match


def test_document_rejects_unsupported_file(client):
    response = client.post("/api/chat/document", content=b"random", headers={"content-type": "image/png"})
    assert response.status_code == 415


def test_document_requires_configured_ocr(client, monkeypatch):
    monkeypatch.setattr(main.settings, "ocr_url", "")
    response = client.post("/api/chat/document", content=b"%PDF-1.5", headers={"content-type": "application/pdf"})
    assert response.status_code == 503


def test_missing_evidence_has_one_contact_link():
    raw = {"relevant": True, "criteria": [
        {"requirement": "RAG", "status": "match", "evidence": 1},
        {"requirement": "Oracle", "status": "match", "evidence": 99},
        {"requirement": "Java", "status": "unknown", "evidence": None},
    ]}
    reply = document_match.render(json.dumps(raw), ["Sun Ha Eat uses RAG"], "owner@example.com", "en")
    assert "Sun Ha Eat uses RAG" in reply
    assert reply.count("No evidence in the portfolio") == 2
    assert reply.count("https://mail.google.com/") == 1


def test_unrelated_document_does_not_offer_contact():
    reply = document_match.render('{"relevant":false,"criteria":[]}', [], "owner@example.com", "th")
    assert "เกณฑ์งาน" in reply
    assert "owner@example.com" not in reply


def test_partial_match_uses_portfolio_evidence_and_a_contact():
    raw = json.dumps({"relevant": True, "criteria": [
        {"requirement": "Production RAG with Oracle Database", "status": "partial", "evidence": 1},
    ]})
    reply = document_match.render(raw, ["Sun Ha Eat uses PostgreSQL and RAG"], "owner@example.com", "en")
    assert "Partial match" in reply
    assert "Sun Ha Eat uses PostgreSQL and RAG" in reply
    assert "owner@example.com" in reply


def test_document_rejects_over_limit_even_with_valid_signature(client):
    response = client.post("/api/chat/document", content=b"%PDF-" + b"x" * 4_000_000,
                           headers={"content-type": "application/pdf"})
    assert response.status_code == 413


def test_document_uploads_stay_disabled_until_enabled(client, monkeypatch):
    monkeypatch.setattr(main.settings, "document_uploads_enabled", False)
    monkeypatch.setattr(main.settings, "ocr_url", "https://worker.invalid/extract")
    monkeypatch.setattr(main.settings, "ocr_token", "test-only")
    response = client.post("/api/chat/document", content=b"%PDF-1.5",
                           headers={"content-type": "application/pdf"})
    assert response.status_code == 503


def test_enabled_upload_compares_extracted_text(client, monkeypatch):
    from types import SimpleNamespace
    from app import document_api

    worker_url = "https://worker.invalid/extract"

    class Worker:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def post(self, url, content, headers):
            assert url == worker_url
            assert content == b"%PDF-1.5"
            return SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                                   json=lambda: {"text": "RAG and Oracle experience required"})

    model = SimpleNamespace(generate=lambda *_: json.dumps({"relevant": True, "criteria": [
        {"requirement": "Oracle experience", "status": "unknown", "evidence": None}
    ]}))
    monkeypatch.setattr(main.settings, "document_uploads_enabled", True)
    monkeypatch.setattr(main.settings, "ocr_url", worker_url)
    monkeypatch.setattr(main.settings, "ocr_token", "test-only")
    monkeypatch.setattr(main, "get_deps", lambda: (model, None))
    monkeypatch.setattr(main, "limiter", SimpleNamespace(check=lambda *_: None))
    monkeypatch.setattr(document_api.httpx, "AsyncClient", Worker)
    monkeypatch.setattr(document_api, "load_profile", lambda: {"contact": {"email": "owner@example.com"}})

    response = client.post("/api/chat/document", content=b"%PDF-1.5",
                           headers={"content-type": "application/pdf"})
    assert response.status_code == 200
    assert "Oracle experience" in response.json()["text"]
    assert "owner@example.com" in response.json()["text"]

import base64

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_extraction_requires_configured_provider(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    response = client.post("/api/v1/extractions", json={"image": "invalid", "consent": True})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ocr_unavailable"


def test_extraction_rejects_unconsented_or_invalid_input(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    for body in [
        {"image": "data:image/jpeg;base64,YWJj", "consent": False},
        {"image": "https://example.com/private.jpg", "consent": True},
    ]:
        response = client.post("/api/v1/extractions", json=body)
        assert response.status_code == 422


def test_groq_reader_uses_server_key_and_returns_reviewable_text(monkeypatch):
    import app.extraction as extraction

    seen = {}

    def fake_provider(image, key):
        seen["image"] = image
        seen["key"] = key
        return {"choices": [{"message": {"content": '{"text":"TEST ITEM 2 10.00 20.00"}'}}]}

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setattr(extraction, "call_provider", fake_provider)
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"fakepixels").decode()
    response = TestClient(app).post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json() == {"text": "TEST ITEM 2 10.00 20.00", "requires_review": True, "provider": "Groq"}
    assert seen["key"] == "test-secret"
    assert seen["image"] == image

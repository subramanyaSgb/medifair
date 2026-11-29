from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_extraction_requires_configured_provider(monkeypatch):
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)
    response = client.post("/api/v1/extractions", json={"image": "invalid", "consent": True})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ocr_unavailable"


def test_extraction_rejects_unconsented_or_invalid_input(monkeypatch):
    monkeypatch.setenv("OCR_SPACE_API_KEY", "test-only")
    for body in [
        {"image": "data:image/jpeg;base64,YWJj", "consent": False},
        {"image": "https://example.com/private.jpg", "consent": True},
    ]:
        response = client.post("/api/v1/extractions", json=body)
        assert response.status_code == 422

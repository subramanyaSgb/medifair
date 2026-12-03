import base64
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Event

from fastapi.testclient import TestClient

from app import extraction
from app.main import app

PHOTO = "data:image/png;base64," + base64.b64encode(
    b"\x89PNG\r\n\x1a\n" + b"test pixels"
).decode()


def test_ocr_limits_concurrent_reads_and_releases_a_slot(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)
    monkeypatch.delenv("MEDIFAIR_UPLOADS_DISABLED", raising=False)
    monkeypatch.setattr(extraction, "ocr_slots", BoundedSemaphore(1), raising=False)
    entered = Event()
    release = Event()
    calls = []

    def provider(*args):
        calls.append(None)
        entered.set()
        release.wait(5)
        return {"choices": [{"finish_reason": "stop", "message": {
            "content": '{"document_type":"bill","text":"SAMPLE ITEM 1 2.00 2.00"}'
        }}]}

    def read():
        return TestClient(app).post("/api/v1/extractions", json={"image": PHOTO, "consent": True})

    monkeypatch.setattr(extraction, "call_provider", provider)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(read)
        try:
            assert entered.wait(5)
            busy = read()
            assert busy.status_code == 503
            assert busy.headers["Retry-After"] == "3"
            assert busy.json()["error"]["code"] == "reader_busy"
            assert len(calls) == 1
        finally:
            release.set()
        assert first.result(timeout=5).status_code == 200

    assert read().status_code == 200
    assert len(calls) == 2

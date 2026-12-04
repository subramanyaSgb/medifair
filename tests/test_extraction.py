import base64
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_groq_prompt_transcribes_visible_total_without_calculating_one(monkeypatch):
    import app.extraction as extraction

    class ProviderResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, _):
            return b'{"choices": []}'

    seen = {}

    def fake_urlopen(request, timeout):
        seen.update(json.loads(request.data))
        return ProviderResponse()

    monkeypatch.setattr(extraction, "urlopen", fake_urlopen)
    extraction.call_provider("data:image/jpeg;base64,AAA", "test-key")
    instruction = seen["messages"][0]["content"]
    assert "clearly labeled printed total" in instruction
    assert "Do not calculate a total" in instruction
    assert "store" not in seen  # The Chat API does not support this parameter.
    assert seen["max_completion_tokens"] == 2048
    assert seen["messages"][1]["content"][1]["image_url"]["url"] == "data:image/jpeg;base64,AAA"
    output = seen["response_format"]["json_schema"]
    assert output["strict"] is True
    assert set(output["schema"]["required"]) == {"document_type", "text"}
    assert output["schema"]["additionalProperties"] is False


def test_extraction_requires_configured_provider(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)
    response = client.post("/api/v1/extractions", json={"image": "invalid", "consent": True})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ocr_unavailable"


def test_upload_kill_switch_blocks_provider_calls_and_health_advertising(monkeypatch):
    import app.extraction as extraction

    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "1")
    monkeypatch.setattr(extraction, "call_provider", lambda *args: (_ for _ in ()).throw(
        AssertionError("Provider must not be called")
    ))
    response = client.post("/api/v1/extractions", json={"image": "invalid", "consent": True})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "uploads_disabled"
    health = client.get("/healthz").json()
    assert health["uploads_enabled"] is False
    assert health["uploads_disabled"] is True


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
        return {"choices": [{"finish_reason": "stop", "message": {
            "content": '{"document_type":"bill","text":"TEST ITEM 2 10.00 20.00"}'
        }}]}

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "backup-test-secret")
    monkeypatch.setattr(extraction, "call_provider", fake_provider)
    monkeypatch.setattr(extraction, "call_ocr_space", lambda image, key: (_ for _ in ()).throw(
        AssertionError("Backup should not run after Groq succeeds")
    ))
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"fakepixels").decode()
    response = TestClient(app).post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json() == {"text": "TEST ITEM 2 10.00 20.00", "requires_review": True, "provider": "Groq"}
    assert seen["key"] == "test-secret"
    assert seen["image"] == image


def test_ocr_space_takes_over_when_groq_fails(monkeypatch):
    import app.extraction as extraction

    seen = []

    def failed_groq(image, key):
        seen.append(("Groq", key, image))
        raise TimeoutError("private upstream detail")

    def backup(image, key):
        seen.append(("OCR.space", key, image))
        return {"IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": "BACKUP ITEM 1 5.00 5.00"}]}

    monkeypatch.setenv("GROQ_API_KEY", "groq-test-secret")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "ocr-test-secret")
    monkeypatch.setattr(extraction, "call_provider", failed_groq)
    monkeypatch.setattr(extraction, "call_ocr_space", backup)
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json() == {
        "text": "BACKUP ITEM 1 5.00 5.00", "requires_review": True, "provider": "OCR.space"
    }
    assert seen == [("Groq", "groq-test-secret", image), ("OCR.space", "ocr-test-secret", image)]


def test_empty_groq_result_uses_backup(monkeypatch):
    import app.extraction as extraction

    monkeypatch.setenv("GROQ_API_KEY", "groq-test-secret")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "ocr-test-secret")
    monkeypatch.setattr(extraction, "call_provider", lambda image, key: {
        "choices": [{"finish_reason": "stop", "message": {
            "content": '{"document_type":"unclear","text":""}'
        }}]
    })
    monkeypatch.setattr(extraction, "call_ocr_space", lambda image, key: {
        "IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": "BACKUP ITEM 1 5.00 5.00"}]
    })
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json()["provider"] == "OCR.space"


def test_ocr_space_can_read_when_groq_is_unconfigured(monkeypatch):
    import app.extraction as extraction

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OCR_SPACE_API_KEY", "ocr-test-secret")
    monkeypatch.setattr(extraction, "call_ocr_space", lambda image, key: {
        "IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": "ONLY BACKUP 1 5.00 5.00"}]
    })
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json()["provider"] == "OCR.space"
    assert client.get("/healthz").json()["uploads_enabled"] is True
    assert client.get("/healthz").json()["ocr_backup_enabled"] is True


def test_both_provider_failures_do_not_expose_upstream_details(monkeypatch):
    import app.extraction as extraction

    monkeypatch.setenv("GROQ_API_KEY", "groq-test-secret")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "ocr-test-secret")
    monkeypatch.setattr(extraction, "call_provider", lambda image, key: (_ for _ in ()).throw(
        TimeoutError("private Groq detail")
    ))
    monkeypatch.setattr(extraction, "call_ocr_space", lambda image, key: (_ for _ in ()).throw(
        TimeoutError("private OCR detail")
    ))
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "provider_unavailable"
    assert "private" not in response.text


def test_groq_unsupported_document_never_returns_text_or_calls_backup(monkeypatch):
    import app.extraction as extraction

    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "backup-test-key")
    monkeypatch.setattr(extraction, "call_provider", lambda *args: {
        "choices": [{"finish_reason": "stop", "message": {
            "content": '{"document_type":"unsupported","text":"PRIVATE RX MOCK"}'
        }}]
    })
    monkeypatch.setattr(extraction, "call_ocr_space", lambda *args: (_ for _ in ()).throw(
        AssertionError("An explicit unsupported classification must not trigger a second provider")
    ))
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unsupported_document"
    assert "handwritten prescriptions" in response.json()["error"]["message"]
    assert "PRIVATE RX MOCK" not in response.text


def test_ocr_backup_conservative_prescription_header_rejection(monkeypatch):
    import app.extraction as extraction

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OCR_SPACE_API_KEY", "test-only")
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    for sample, status in [
        ("Medical prescription:\nPRIVATE RX MOCK\nTake one daily", 422),
        ("Prescription\nTAX INVOICE\nTEST ITEM 1 5.00 5.00", 200),
        ("Prescription\nTEST ITEM 1 5.00 5.00", 200),
        ("Prescription charge 1 5.00 5.00", 200),
    ]:
        monkeypatch.setattr(extraction, "call_ocr_space", lambda *args, sample=sample: {
            "IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": sample}]
        })
        response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
        assert response.status_code == status
        if status == 422:
            assert response.json()["error"]["code"] == "unsupported_document"
            assert "PRIVATE RX MOCK" not in response.text


@pytest.mark.parametrize(
    ("reason", "content"),
    [
        ("length", '{"document_type":"bill","text":"INCOMPLETE PRIVATE MOCK"}'),
        ("stop", '{"text":"INCOMPLETE PRIVATE MOCK"}'),
        ("stop", '{"document_type":"bill","text":"TEST ITEM","patient":"PRIVATE MOCK"}'),
        ("stop", '{"document_type":"bill","text":1}'),
        ("stop", '{"document_type":"bill","text":"duplicate","text":"PRIVATE MOCK"}'),
        ("stop", '{"document_type":"unrecognized","text":"PRIVATE MOCK"}'),
        ("stop", json.dumps({"document_type": "bill", "text": "x" * 30_001})),
    ],
)
def test_malformed_or_truncated_groq_output_is_not_returned(reason, content, monkeypatch):
    import app.extraction as extraction

    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)
    monkeypatch.setattr(extraction, "call_provider", lambda *args: {
        "choices": [{"finish_reason": reason, "message": {"content": content}}]
    })
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "provider_unavailable"
    assert "PRIVATE MOCK" not in response.text


@pytest.mark.parametrize("provider", ["Groq", "OCR.space"])
def test_providers_drop_explicit_identity_lines_without_removing_charges(provider, monkeypatch):
    import app.extraction as extraction

    text = (
        "Patient Name: Fictional Person\nDoctor: Sample Name\nUHID: MOCK 111\n"
        "Patient phone: MOCK 222\nPatient address: Fictional Lane\n"
        "Patient Name - Fictional MOCK ENGLISH\nＭｏｂｉｌｅ：MOCK FULLWIDTH\n"
        "ರೋಗಿಯ ಹೆಸರು: MOCK KN NAME\nಮೊಬೈಲ್ ಸಂಖ್ಯೆ = MOCK KN MOBILE\n"
        "मरीज़ का नाम — MOCK HI NAME\nरोगी का पता: MOCK HI ADDRESS\n"
        "రోగి పేరు : MOCK TE NAME\nమొబైల్ నంబర్: MOCK TE MOBILE\n"
        "DOCTOR CONSULTATION 1 20.00 20.00\nTEST ITEM 1 10.00 10.00\n"
        "ರೋಗಿ ಸೇವೆ 1 1.00 1.00\nरोगी सेवा 1 1.00 1.00\nరోగి సేవ 1 1.00 1.00\n"
        "Bill date: 2024-02-29\nGSTIN: SYNTHETIC-ID\nGST TOTAL 33.00"
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)
    if provider == "Groq":
        monkeypatch.setenv("GROQ_API_KEY", "test-only")
        monkeypatch.setattr(extraction, "call_provider", lambda *args: {
            "choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps({"document_type": "bill", "text": text})
            }}]
        })
    else:
        monkeypatch.setenv("OCR_SPACE_API_KEY", "test-only")
        monkeypatch.setattr(extraction, "call_ocr_space", lambda *args: {
            "IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": text}]
        })
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json()["provider"] == provider
    assert response.json()["text"] == (
        "DOCTOR CONSULTATION 1 20.00 20.00\nTEST ITEM 1 10.00 10.00\n"
        "ರೋಗಿ ಸೇವೆ 1 1.00 1.00\nरोगी सेवा 1 1.00 1.00\nరోగి సేవ 1 1.00 1.00\n"
        "Bill date: 2024-02-29\nGSTIN: SYNTHETIC-ID\nGST TOTAL 33.00"
    )


def test_line_retry_mode_is_explicit_and_still_requires_consent(monkeypatch):
    import app.extraction as extraction

    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    seen = []

    def model(image, key, mode):
        seen.append((image, mode))
        return {"choices": [{"finish_reason": "stop", "message": {
            "content": '{"document_type":"bill","text":"BILL LINE 1 4.00 4.00"}'
        }}]}

    monkeypatch.setattr(extraction, "call_provider", model)
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    payload = {"image": image, "consent": False, "mode": "line_retry"}
    assert client.post("/api/v1/extractions", json=payload).status_code == 422
    invalid = client.post("/api/v1/extractions", json={**payload, "consent": True, "mode": "other"})
    assert invalid.status_code == 422
    assert not seen
    response = client.post("/api/v1/extractions", json={**payload, "consent": True})
    assert response.status_code == 200
    assert response.json()["requires_review"]
    assert seen == [(image, "line_retry")]


@pytest.mark.parametrize("provider", ["Groq", "OCR.space"])
def test_explicit_identity_after_a_visible_separator_is_not_returned(provider, monkeypatch):
    import app.extraction as extraction

    text = (
        "Receipt: SYNTHETIC-9 | Patient Name: MOCK EN | MOCK CONTINUATION\n"
        "TEST ITEM 1 10.00 10.00\tUHID: MOCK ID\n"
        "GSTIN: SYNTHETIC-ID；Ｍｏｂｉｌｅ：MOCK FULLWIDTH\n"
        "ITEM ₹10.00 | ರೋಗಿಯ ಹೆಸರು: MOCK KN\n"
        "Bill date: 2024-02-29 ; रोगी का पता: MOCK HI\n"
        "GRAND TOTAL 10.00｜రోగి పేరు: MOCK TE\n"
        "Patient Name: MOCK FIRST | MOCK SECOND\n"
        "PATIENT CONSULTATION | FOLLOW-UP 1 20.00 20.00\n"
        "TEST | STRIP; COATED 1 5.00 5.00\n"
        "SYNTHETIC TAPE 2 4.00 8.00   Patient  name: MOCK ALIGNED NAME\n"
        "INVOICE TOTAL 43.00\u00a0\u00a0MRN = MOCK ALIGNED NUMBER\n"
        "TEST  DOUBLE SPACING 1 2.00 2.00"
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)
    if provider == "Groq":
        monkeypatch.setenv("GROQ_API_KEY", "test-only")
        monkeypatch.setattr(extraction, "call_provider", lambda *args: {
            "choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps({"document_type": "bill", "text": text})
            }}]
        })
    else:
        monkeypatch.setenv("OCR_SPACE_API_KEY", "test-only")
        monkeypatch.setattr(extraction, "call_ocr_space", lambda *args: {
            "IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": text}]
        })
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 200
    assert response.json()["provider"] == provider
    assert "MOCK" not in response.text
    assert response.json()["text"] == (
        "Receipt: SYNTHETIC-9\nTEST ITEM 1 10.00 10.00\n"
        "GSTIN: SYNTHETIC-ID\nITEM ₹10.00\nBill date: 2024-02-29\nGRAND TOTAL 10.00\n"
        "PATIENT CONSULTATION | FOLLOW-UP 1 20.00 20.00\nTEST | STRIP; COATED 1 5.00 5.00\n"
        "SYNTHETIC TAPE 2 4.00 8.00\n"
        "INVOICE TOTAL 43.00\n"
        "TEST  DOUBLE SPACING 1 2.00 2.00"
    )


@pytest.mark.parametrize("provider", ["Groq", "OCR.space"])
@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Patient Name: MOCK NAME\nMobile: MOCK CONTACT", "no_bill_details"),
        ("PRESCRIPTION\nPATIENT NAME: MOCK TOTAL\nMobile: MOCK CONTACT", "unsupported_document"),
    ],
)
def test_private_text_blocks_backup_and_is_not_bill_evidence(provider, text, code, monkeypatch):
    import app.extraction as extraction

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OCR_SPACE_API_KEY", "test-only")
    seen = []
    if provider == "Groq":
        monkeypatch.setenv("GROQ_API_KEY", "test-only")

        def primary(*args):
            seen.append("Groq")
            return {"choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps({"document_type": "bill", "text": text})
            }}]}

        monkeypatch.setattr(extraction, "call_provider", primary)

    def backup(*args):
        seen.append("OCR.space")
        return {"IsErroredOnProcessing": False, "ParsedResults": [{"ParsedText": text}]}

    monkeypatch.setattr(extraction, "call_ocr_space", backup)
    image = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"pixels").decode()
    response = client.post("/api/v1/extractions", json={"image": image, "consent": True})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert "MOCK" not in response.text
    assert seen == [provider]

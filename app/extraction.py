"""In-memory OCR.space adapter. Credentials and bill contents never enter logs."""

import base64
import binascii
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import APIRouter
from fastapi import Request as APIRequest
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

router = APIRouter()
MAX_IMAGE_BYTES = 1_000_000
MAX_REQUEST_BYTES = 1_400_000


def failure(code, message, status):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def call_provider(image, key):
    request = Request(
        "https://api.ocr.space/parse/image",
        data=urlencode(
            {
                "base64Image": image,
                "OCREngine": "2",
                "isTable": "true",
                "isOverlayRequired": "false",
                "isCreateSearchablePdf": "false",
            }
        ).encode(),
        headers={"apikey": key, "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urlopen(request, timeout=25) as response:
        result = response.read(2_000_001)
        if len(result) > 2_000_000:
            raise ValueError("Provider response too large")
        return json.loads(result)


@router.post("/api/v1/extractions")
async def extract(request: APIRequest):
    key = os.environ.get("OCR_SPACE_API_KEY")
    if not key:
        return failure("ocr_unavailable", "Bill reading is awaiting provider setup.", 503)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST_BYTES:
            return failure("image_too_large", "Choose an image smaller than 1 MB.", 413)
        body.extend(chunk)
    try:
        payload = json.loads(body)
        if not isinstance(payload, dict) or payload.get("consent") is not True:
            raise ValueError("Consent required")
        image = payload["image"]
        prefix, encoded = image.split(",", 1)
        if prefix not in {"data:image/jpeg;base64", "data:image/png;base64"}:
            raise ValueError("Unsupported image")
        decoded = base64.b64decode(encoded, validate=True)
        if not decoded or len(decoded) > MAX_IMAGE_BYTES:
            raise ValueError("Image size")
        valid = (prefix == "data:image/jpeg;base64" and decoded.startswith(b"\xff\xd8\xff")) or (
            prefix == "data:image/png;base64" and decoded.startswith(b"\x89PNG\r\n\x1a\n")
        )
        if not valid:
            raise ValueError("Invalid signature")
    except (ValueError, KeyError, TypeError, AttributeError, binascii.Error):
        return failure("invalid_image", "Confirm consent and choose a JPEG or PNG under 1 MB.", 422)
    try:
        result = await run_in_threadpool(call_provider, image, key)
        if result.get("IsErroredOnProcessing"):
            return failure("ocr_failed", "The provider could not read this image. Try a clearer photo.", 502)
        pages = result.get("ParsedResults") or []
        text = "\n".join(page.get("ParsedText", "") for page in pages).strip()
        if not text:
            return failure("no_text", "No text was found. Try a clearer photo.", 422)
        return {"text": text, "requires_review": True, "provider": "OCR.space"}
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError, AttributeError):
        return failure(
            "provider_unavailable", "Bill reading is temporarily unavailable. Try again later.", 502
        )

"""Verify the exact consented JPEG excludes source metadata in synthetic photo fixtures."""
import base64
import os
import struct
import zlib

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url

SENTINEL = b"MEDIFAIR-FICTIONAL-SOURCE-METADATA"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def png_text_metadata():
    end = PNG.index(b"IEND") - 4
    data = b"Comment\0" + SENTINEL
    chunk = b"tEXt" + data
    return PNG[:end] + struct.pack(">I", len(data)) + chunk + struct.pack(">I", zlib.crc32(chunk)) + PNG[end:]


def jpeg_exif_metadata(jpeg):
    assert jpeg.startswith(b"\xff\xd8")
    # TIFF little endian: one ImageDescription (0x010e) entry in IFD0.
    value = SENTINEL + b"\0"
    tiff = b"II" + struct.pack("<HIHHHII", 42, 8, 1, 0x010E, 2, len(value), 26)
    exif = b"Exif\0\0" + tiff + struct.pack("<I", 0) + value
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + jpeg[2:]


@pytest.mark.parametrize("kind", ["png", "jpeg"])
def test_original_photo_metadata_does_not_leave_with_exact_preview(base_url, kind):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 850})
        sent = []

        def reader(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"text": "FICTIONAL ITEM 1 10.00 10.00"})

        page.route("**/api/v1/extractions", reader)
        page.goto(base_url + "/?screen=capture")
        if kind == "jpeg":
            ordinary_jpeg = page.evaluate("""() => {
                const canvas = document.createElement('canvas');
                canvas.width = canvas.height = 20;
                return canvas.toDataURL('image/jpeg').split(',')[1];
            }""")
            source = jpeg_exif_metadata(base64.b64decode(ordinary_jpeg))
        else:
            source = png_text_metadata()
        assert SENTINEL in source
        page.evaluate("""() => {
            const create = URL.createObjectURL.bind(URL);
            URL.createObjectURL = blob => { window.currentPreview = blob; return create(blob); };
        }""")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": f"Fictional-Private-File-Name.{kind}", "mimeType": f"image/{kind}", "buffer": source}
        )
        page.get_by_role("button", name="Preview exact image").click()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        read_preview = "async () => [...new Uint8Array(await window.currentPreview.arrayBuffer())]"
        preview = bytes(page.evaluate(read_preview))
        assert preview.startswith(b"\xff\xd8")
        assert SENTINEL not in preview
        assert not sent
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        expect(page.get_by_label("Extracted bill text")).to_have_value("FICTIONAL ITEM 1 10.00 10.00")
        assert len(sent) == 1
        image = sent[0]["image"]
        assert image.startswith("data:image/jpeg;base64,")
        assert base64.b64decode(image.split(",", 1)[1]) == preview
        assert sent[0] == {"image": image, "consent": True}
        browser.close()

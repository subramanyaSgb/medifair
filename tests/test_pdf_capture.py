import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


def synthetic_pdf(pages=1):
    """Small valid PDF with no private data and a deliberately ignored open action."""
    kids = " ".join(f"{5 + i} 0 R" for i in range(pages))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /S /URI /URI (https://example.invalid/must-not-open) >>",
    ]
    stream = b"BT /F1 20 Tf 20 100 Td (SYNTHETIC BILL 2 10.00 20.00) Tj ET"
    for _ in range(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 180] /Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {5 + pages} 0 R >>".encode()
        )
    objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
    result = b"%PDF-1.7\n"
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(result))
        result += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(result)
    result += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    result += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    return result


def test_one_page_pdf_is_local_and_only_exact_redacted_jpeg_leaves_after_consent(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 900})
        requests, sent = [], []
        page.on("request", lambda request: requests.append(request.url))
        page.on("worker", lambda worker: requests.append(worker.url))

        def provider(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"text": "SYNTHETIC ITEM 2 10.00 20.00"})

        page.route("**/api/v1/extractions", provider)
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        picker.set_input_files(
            {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf()}
        )
        preview_button = page.get_by_role("button", name="Preview exact image")
        read = page.get_by_role("button", name="Read redacted bill")
        expect(preview_button).to_be_enabled(timeout=15000)
        expect(read).to_be_disabled()
        assert not sent
        canvas = page.locator("canvas")
        assert canvas.evaluate("canvas => canvas.width") == 640
        assert canvas.evaluate(
            "canvas => canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data"
            ".some((channel, index) => index % 4 === 0 && channel < 100)"
        ), "The PDF's printed text should be visibly painted, not a blank page."
        box = canvas.bounding_box()
        page.mouse.move(box["x"] + 10, box["y"] + 10)
        page.mouse.down()
        page.mouse.move(box["x"] + 45, box["y"] + 45)
        page.mouse.up()
        assert canvas.evaluate("canvas => canvas.getContext('2d').getImageData(40,40,1,1).data[0]") == 0

        page.evaluate("""() => {
          const create = URL.createObjectURL.bind(URL);
          URL.createObjectURL = blob => { window.previewBlob = blob; return create(blob); };
        }""")
        preview_button.click()
        preview = page.get_by_alt_text("Exact image to be sent for reading")
        expect(preview).to_be_visible()
        encoded = page.evaluate("""async () => {
          const bytes = new Uint8Array(await window.previewBlob.arrayBuffer());
          return btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''));
        }""")
        assert not sent
        page.get_by_role("checkbox").check()
        read.click()
        expect(page.get_by_label("Extracted bill text")).to_have_value("SYNTHETIC ITEM 2 10.00 20.00")
        assert len(sent) == 1
        assert sent[0] == {"image": f"data:image/jpeg;base64,{encoded}", "consent": True}
        assert base64.b64decode(encoded).startswith(b"\xff\xd8\xff")
        assert all(url.startswith((base_url, "blob:", "data:")) for url in requests)
        assert len(page.context.pages) == 1
        assert page.request.get(base_url + "/assets/pdfjs-6.5.438/pdf.worker.min.mjs").headers[
            "content-security-policy"
        ] == "default-src 'none'; script-src 'self'; connect-src 'none'"
        browser.close()


def test_rejects_multi_page_pdf_and_corrupt_file_without_consent_or_upload(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        picker.set_input_files(
            {"name": "multi.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        expect(page.get_by_role("status")).to_contain_text("This PDF has 2 pages", timeout=15000)
        expect(page.get_by_role("button", name="Preview exact image")).to_be_disabled()
        expect(page.get_by_role("checkbox")).to_be_disabled()
        picker.set_input_files({"name": "broken.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7\n"})
        expect(page.get_by_role("status")).to_contain_text("This PDF could not be opened", timeout=15000)
        expect(page.get_by_role("button", name="Read redacted bill")).to_be_disabled()
        assert not any("/api/v1/extractions" in url for url in requests)
        browser.close()

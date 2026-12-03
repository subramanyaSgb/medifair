import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"><rect width="1" height="1"/></svg>'


def test_capture_checks_photo_bytes_and_discards_old_consent(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo")
        preview = page.get_by_role("button", name="Preview exact image")
        read = page.get_by_role("button", name="Read redacted bill")

        # Some mobile file providers supply a generic MIME type even for actual PNGs.
        picker.set_input_files({"name": "scan.png", "mimeType": "application/octet-stream", "buffer": PNG})
        expect(preview).to_be_enabled()
        preview.click()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        page.get_by_role("checkbox").check()
        expect(read).to_be_enabled()

        # A renamed non-image must not inherit the old image's consent or become previewable.
        picker.set_input_files({"name": "bill.png", "mimeType": "image/png", "buffer": SVG})
        expect(page.get_by_role("status")).to_contain_text("not a valid JPEG or PNG")
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_have_count(0)
        expect(preview).to_be_disabled()
        expect(read).to_be_disabled()

        # Do not accept an image explicitly declared as a different image type.
        picker.set_input_files({"name": "bill.jpg", "mimeType": "image/jpeg", "buffer": PNG})
        expect(page.get_by_role("status")).to_contain_text("does not match")
        expect(preview).to_be_disabled()
        browser.close()


def test_file_limit_and_self_identified_prescription_cannot_upload(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        sent = []
        page.route("**/api/v1/extractions", lambda route: (sent.append(route.request.url), route.abort()))
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        preview = page.get_by_role("button", name="Preview exact image")
        picker.set_input_files(
            {"name": "oversized.png", "mimeType": "image/png", "buffer": PNG.ljust(8_000_001, b"\x00")}
        )
        expect(page.get_by_role("status")).to_contain_text("8 MB")
        expect(preview).to_be_disabled()
        picker.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG})
        preview.click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="This is a prescription or not an itemised bill").click()
        expect(page.get_by_role("status")).to_contain_text("Prescriptions and other documents")
        expect(page.get_by_role("checkbox")).not_to_be_checked()
        expect(preview).to_be_disabled()
        expect(page.get_by_role("button", name="Read redacted bill")).to_be_disabled()
        assert not sent
        browser.close()

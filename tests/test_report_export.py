"""FR-60–66: export only the current confirmed bill arithmetic, locally."""
import base64
import os
from datetime import date

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url


def test_confirmed_arithmetic_download_is_private_and_printable(base_url, tmp_path):
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "TEST ITEM 2 10.00 20.00\nTOTAL 19.00",
            "requires_review": True,
        }))
        page.goto(base_url + "/?screen=capture")
        export = page.get_by_role("button", name="Download printable report")
        expect(export).to_have_count(0)
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        item = page.get_by_role("group", name="Item 1", exact=True)
        item.get_by_label("Description", exact=True).fill("TEST <img src=https://example.invalid>")
        item.get_by_label("I checked this item against the photo").check()
        page.get_by_label("I checked the printed total against the photo").check()
        page.get_by_text("1 other OCR line to inspect", exact=True).click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        expect(export).to_have_count(0)
        page.get_by_role("button", name="Check confirmed items").click()
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        with page.expect_download() as result:
            export.click(timeout=1500)
        downloaded = result.value
        assert downloaded.suggested_filename == "medifair-arithmetic-report.html"
        output = tmp_path / downloaded.suggested_filename
        downloaded.save_as(output)
        raw = output.read_text(encoding="utf-8")
        assert "<img " not in raw
        assert "data:image" not in raw
        opened = browser.new_page(viewport={"width": 360, "height": 800})
        requests = []
        opened.on("request", lambda request: requests.append(request.url))
        opened.goto(output.as_uri())
        expect(opened.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        expect(opened.get_by_role("table")).to_contain_text("TEST <img src=https://example.invalid>")
        expect(opened.get_by_role("table")).to_contain_text("₹20.00")
        expect(opened.get_by_text("Item sum minus printed total: ₹1.00")).to_be_visible()
        expect(opened.get_by_text("User-confirmed bill entries", exact=False)).to_be_visible()
        expect(opened.get_by_text(date.today().isoformat(), exact=False)).to_be_visible()
        expect(opened.get_by_text("Medicine price comparison not available")).to_be_visible()
        assert not [url for url in requests if url.startswith(("http:", "https:"))]
        assert opened.evaluate("document.body.scrollWidth") == 360
        assert opened.pdf().startswith(b"%PDF-")
        item.get_by_label("Amount", exact=True).fill("21.00")
        expect(export).to_have_count(0)
        browser.close()

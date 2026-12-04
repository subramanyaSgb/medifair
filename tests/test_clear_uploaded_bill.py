import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_clear_uploaded_bill_revokes_urls_and_aborts_in_flight_review(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 900})
        page.route(
            "**/api/v1/extractions", lambda route: route.fulfill(json={"text": "SYNTHETIC A 2 10.00 20.00"})
        )
        page.route("**/api/v1/bill-reviews", lambda _: None)
        page.goto(base_url + "/?screen=capture")
        page.evaluate("""() => {
            const revoke = URL.revokeObjectURL.bind(URL);
            window.revokedUrls = [];
            URL.revokeObjectURL = url => { window.revokedUrls.push(url); revoke(url); };
        }""")
        picker = page.get_by_label("Choose bill photo or PDF")
        picker.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG})
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        sent_url = page.get_by_alt_text("Edited bill sent for reading").get_attribute("src")
        page.get_by_label("I checked this item against the photo").check()
        with page.expect_request("**/api/v1/bill-reviews"):
            page.get_by_role("button", name="Check confirmed items").click()
        clear = page.get_by_role("button", name="Clear bill", exact=True)
        clear.click()
        dialog = page.get_by_role("dialog", name="Clear uploaded bill?")
        expect(dialog.get_by_role("button", name="Keep bill")).to_be_focused()
        page.keyboard.press("Escape")
        expect(clear).to_be_focused()
        expect(page.get_by_label("Extracted bill text")).to_be_visible()
        clear.click()
        with page.expect_event(
            "requestfailed", predicate=lambda request: "/api/v1/bill-reviews" in request.url
        ):
            dialog.get_by_role("button", name="Clear this bill").click()
        expect(picker).to_be_focused()
        expect(page.get_by_label("Extracted bill text")).to_have_count(0)
        expect(page.get_by_alt_text("Edited bill sent for reading")).to_have_count(0)
        expect(page.get_by_role("button", name="Read redacted bill")).to_be_disabled()
        assert sent_url in page.evaluate("window.revokedUrls")
        browser.close()

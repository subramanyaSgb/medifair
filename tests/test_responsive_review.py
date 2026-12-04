"""Exercise realistic input boundaries on narrow and wide screens."""
import base64
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
LONG_WORD = "SYNTHETICPHARMACYITEM" * 12


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1024, 1440])
def test_long_ocr_and_validation_keep_review_in_view(base_url, width):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": LONG_WORD + " 2 10.00 20.00", "requires_review": True,
        }))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        item = page.get_by_role("group", name="Item 1", exact=True)
        expect(item.get_by_label("Description")).to_have_value(LONG_WORD)
        item.get_by_label("Amount", exact=True).fill("invalid")
        expect(item.get_by_label("Amount", exact=True)).to_have_attribute("aria-invalid", "true")
        expect(page.get_by_role("button", name="Check confirmed items")).to_be_disabled()
        assert page.locator("body").evaluate("(body) => body.scrollWidth") == width
        item.get_by_label("Amount", exact=True).fill("21.00")
        item.get_by_label("I checked this item against the photo").check()
        unit = item.get_by_label("Billing unit as printed (optional)")
        expect(unit).to_have_value("")
        unit.select_option("pack")
        expect(item.get_by_label("I checked this item against the photo")).not_to_be_checked()
        expect(page.get_by_role("button", name="Check confirmed items")).to_be_disabled()
        item.get_by_label("I checked this item against the photo").check()
        page.get_by_role("button", name="Check confirmed items").click()
        expect(page.get_by_text("Confirmed unit: Pack")).to_be_visible()
        expect(page.get_by_text("Entered item total: ₹21.00")).to_be_visible()
        expect(page.get_by_text("Difference to review", exact=True)).to_be_visible()
        expect(page.get_by_text("Not compared", exact=True)).to_be_visible()
        expect(page.locator('.arithmetic-badge-review span[aria-hidden="true"]')).to_have_text("!")
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        assert page.locator("body").evaluate("(body) => body.scrollWidth") == width
        browser.close()

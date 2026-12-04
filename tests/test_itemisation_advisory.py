import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_total_only_ocr_does_not_imply_overcharge_or_itemisation(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 900})
        page.route(
            "**/api/v1/extractions", lambda route: route.fulfill(json={"text": "SUMMARY\nTOTAL 900.00"})
        )
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "synthetic-summary.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        notice = page.get_by_role("region", name="No itemised charges were recognised")
        expect(notice).to_contain_text("This can be a summary bill or a reading error.")
        expect(notice).to_contain_text("ask the billing desk for an itemised bill")
        expect(page.get_by_role("button", name="Check confirmed items")).to_be_disabled()
        page.get_by_role("button", name="Add missing item").click()
        expect(page.get_by_role("group", name="Item 1", exact=True)).to_be_visible()
        expect(page.get_by_role("button", name="Check confirmed items")).to_be_disabled()
        browser.close()

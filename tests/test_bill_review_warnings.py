import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
OCR_TEXT = (
    "INVOICE DATE: 31/04/2026\n"
    "SYNTHETIC A 2 10.00 19.00\nSYNTHETIC A 2 10.00 19.00\n"
    "SYNTHETIC B 3.50\nROUNDING TEST 1.005 1.00 1.01\n"
    "TOTAL 19.00\nGRAND TOTAL 38.00"
)


def test_review_flags_uncertain_values_without_changing_or_removing_rows(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 900})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={"text": OCR_TEXT}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_text("4 items to review")).to_be_visible()
        expect(page.get_by_text("The reader found multiple totals.", exact=False)).to_be_visible()
        expect(page.get_by_label("Printed bill total")).to_have_value("")
        expect(page.get_by_text("The bill date may be unreadable or invalid.", exact=False)).to_be_visible()
        first = page.get_by_role("group", name="Item 1", exact=True)
        third = page.get_by_role("group", name="Item 3", exact=True)
        fourth = page.get_by_role("group", name="Item 4", exact=True)
        expect(first.get_by_text("Possible repeated row.", exact=False)).to_be_visible()
        expect(first.get_by_text("Quantity × unit price rounds to ₹20.00.", exact=False)).to_be_visible()
        expect(first.get_by_label("Amount", exact=True)).to_have_value("19.00")
        expect(third.get_by_label("Quantity", exact=True)).to_have_attribute("aria-invalid", "true")
        expect(third.get_by_role("checkbox")).to_be_disabled()
        expect(fourth.get_by_text("Quantity × unit price rounds to", exact=False)).to_have_count(0)
        first.get_by_label("Amount", exact=True).fill("20.00")
        expect(first.get_by_text("Possible repeated row.", exact=False)).to_have_count(0)
        expect(first.get_by_text("Quantity × unit price rounds to", exact=False)).to_have_count(0)
        expect(first.get_by_role("checkbox")).not_to_be_checked()
        expect(page.get_by_role("button", name="Check confirmed items")).to_be_disabled()
        browser.close()


def test_date_suggestion_is_optional_confirmed_and_invalidated_on_edit(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 900})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(
            json={"text": "Invoice Date: 29/02/2024\nSYNTHETIC A 2 10.00 20.00"}
        ))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        date = page.get_by_label("Printed bill date", exact=True)
        consent = page.get_by_label("I checked the printed date against the bill")
        check = page.get_by_role("button", name="Check confirmed items")
        expect(date).to_have_value("2024-02-29")
        expect(consent).not_to_be_checked()
        page.get_by_label("I checked this item against the photo").check()
        page.get_by_text("1 other OCR line to inspect").click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        expect(check).to_be_disabled()
        consent.check()
        expect(check).to_be_enabled()
        check.click()
        expect(page.get_by_text("Confirmed bill date: 2024-02-29", exact=True)).to_be_visible()
        date.fill("2024-03-01")
        expect(consent).not_to_be_checked()
        expect(check).to_be_disabled()
        expect(page.get_by_text("Confirmed bill date: 2024-02-29", exact=True)).to_have_count(0)
        date.fill("")
        expect(check).to_be_enabled()
        browser.close()

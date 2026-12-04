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
    "EXTRA COLUMN SAMPLE 3 10.00 12.00 30.00\nTOTAL 19.00\nGRAND TOTAL: UNREADABLE"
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
        expect(page.get_by_text("5 items to review")).to_be_visible()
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
        fifth = page.get_by_role("group", name="Item 5", exact=True)
        expect(fifth.get_by_text("This line has an extra number", exact=False)).to_be_visible()
        expect(fifth.get_by_label("Quantity", exact=True)).to_have_value("")
        expect(fifth.get_by_label("Unit price", exact=True)).to_have_value("")
        expect(fifth.get_by_label("Amount", exact=True)).to_have_value("")
        expect(fifth.get_by_role("checkbox")).to_be_disabled()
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


def test_review_inputs_explain_errors_and_unblock_after_correction(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 900})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(
            json={"text": "SYNTHETIC A 2 10.00 20.00"}
        ))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        item = page.get_by_role("group", name="Item 1", exact=True)
        quantity = item.get_by_label("Quantity", exact=True)
        amount = item.get_by_label("Amount", exact=True)
        total = page.get_by_label("Printed bill total", exact=True)
        check = page.get_by_role("button", name="Check confirmed items")
        quantity.fill("0")
        amount.fill("21.005")
        expect(quantity).to_have_accessible_description(
            "Quantity: enter a number above 0 and up to 100000, with up to 3 decimal places."
        )
        money_hint = (
            "Enter 0 to 100000000, with up to 2 decimal places. "
            "Do not use commas or currency symbols."
        )
        expect(amount).to_have_accessible_description("Amount: " + money_hint)
        expect(item.get_by_label("Unit price", exact=True)).to_have_accessible_description("")
        total.fill("₹20.00")
        expect(total).to_have_accessible_description(money_hint)
        expect(check).to_be_disabled()
        assert page.evaluate("document.body.scrollWidth") == 320

        quantity.fill("2")
        amount.fill("20.00")
        total.fill("19.99")
        expect(amount).to_have_accessible_description("")
        expect(total).to_have_accessible_description("")
        page.get_by_label("I checked this item against the photo").check()
        page.get_by_label("I checked the printed total against the photo").check()
        page.get_by_text("Add printed bill adjustments").click()
        discount = page.get_by_label("Printed discount", exact=True)
        rounding = page.get_by_label("Printed rounding", exact=True)
        discount.fill("-1")
        expect(discount).to_have_attribute("aria-invalid", "true")
        expect(discount).to_have_accessible_description(money_hint)
        rounding.fill("0.001")
        expect(rounding).to_have_accessible_description(
            "Enter -100000000 to 100000000, with up to 2 decimal places. "
            "Do not use commas or currency symbols."
        )
        expect(check).to_be_disabled()
        discount.fill("")
        rounding.fill("-0.01")
        expect(discount).to_have_accessible_description("")
        expect(rounding).to_have_accessible_description("")
        expect(check).to_be_disabled()
        page.get_by_label("I checked these adjustments against the photo").check()
        expect(check).to_be_enabled()
        check.click()
        expect(page.get_by_text("Compared after confirmed adjustments:")).to_be_visible()
        assert page.evaluate("document.body.scrollWidth") == 320
        browser.close()


def test_misread_amount_due_stays_in_other_lines_without_hiding_real_items(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 850})
        text = (
            "SYNTHETIC A 1 15.00 15.00\n"
            "MET PAYABLE 2 12.00 24.00\n"
            "MET PAYABLE 2.756.99\n"
            "NET PAYAB1E: 2,756.99"
        )
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={"text": text}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_text("2 items to review")).to_be_visible()
        item = page.get_by_role("group", name="Item 2", exact=True)
        expect(item.get_by_label("Description")).to_have_value("MET PAYABLE")
        expect(page.get_by_label("Printed bill total", exact=True)).to_have_value("")
        expect(page.get_by_text("A line may be the amount due", exact=False)).to_be_visible()
        page.get_by_text("2 other OCR lines to inspect").click()
        expect(page.get_by_text("MET PAYABLE 2.756.99", exact=True)).to_be_visible()
        expect(page.get_by_text("NET PAYAB1E: 2,756.99", exact=True)).to_be_visible()
        for check in page.get_by_label("I checked this item against the photo").all():
            check.check()
        review = page.get_by_role("button", name="Check confirmed items")
        expect(review).to_be_disabled()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        expect(review).to_be_enabled()
        page.get_by_role("button", name="Add line 1 as item").click()
        expect(page.get_by_text("3 items to review")).to_be_visible()
        expect(review).to_be_disabled()
        page.get_by_label("Extracted bill text").fill(text + "\nTOTAL 39.00")
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_text("2 items to review")).to_be_visible()
        expect(page.get_by_text("3 other OCR lines to inspect")).to_be_visible()
        expect(page.get_by_label("Printed bill total", exact=True)).to_have_value("")
        page.get_by_label("Extracted bill text").fill("SYNTHETIC A 1 15.00 15.00\nGRAND TOTAL: UNREADABLE")
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_text("The printed total could not be read reliably.", exact=False)).to_be_visible()
        expect(page.get_by_label("Printed bill total", exact=True)).to_have_value("")
        assert page.evaluate("document.body.scrollWidth") == 320
        browser.close()

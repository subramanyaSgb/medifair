"""Announce bill-review connection errors beside the button and preserve edits."""
import base64
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_offline_lost_or_stalled_request_can_retry_confirmed_items(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "TEST ITEM 2 10.00 20.00", "requires_review": True,
        }))
        sent = []
        stalled = []

        def fail_once(route):
            sent.append(route.request.post_data_json)
            if len(sent) == 1:
                route.abort()
            elif len(sent) == 2:
                stalled.append(route)
            else:
                route.continue_()

        page.route("**/api/v1/bill-reviews", fail_once)
        page.clock.install()
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "sample.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        confirm = page.get_by_label("I checked this item against the photo")
        confirm.check()
        check = page.get_by_role("button", name="Check confirmed items")
        review_status = page.locator("#bill-review-status")
        page.context.set_offline(True)
        check.click()
        expect(review_status).to_contain_text("You’re offline.")
        expect(confirm).to_be_checked()
        assert not sent
        page.context.set_offline(False)
        check.click()
        expect(review_status).to_contain_text("The connection dropped.")
        expect(confirm).to_be_checked()
        with page.expect_request("**/api/v1/bill-reviews"):
            check.click()
        expect(page.get_by_role("button", name="Checking...")).to_be_disabled()
        page.clock.fast_forward(15_100)
        expect(review_status).to_contain_text("The bill check took too long.")
        expect(confirm).to_be_checked()
        check.click()
        expect(review_status).to_have_text("Bill arithmetic is ready below.")
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        assert len(sent) == 3 and len(stalled) == 1 and all(payload == sent[0] for payload in sent)
        page.get_by_label("Quantity", exact=True).fill("3")
        expect(review_status).to_have_text("")
        expect(confirm).not_to_be_checked()
        browser.close()


def test_incomplete_success_never_creates_a_downloadable_report(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 800})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "TEST ITEM 2 10.00 20.00", "requires_review": True,
        }))
        attempts = []

        def stub_review(route):
            attempts.append(route.request.post_data_json)
            if len(attempts) == 1:
                route.fulfill(status=200, json={"lines": []})
            else:
                route.continue_()

        page.route("**/api/v1/bill-reviews", stub_review)
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "sample.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        confirm = page.get_by_label("I checked this item against the photo")
        confirm.check()
        check = page.get_by_role("button", name="Check confirmed items")
        status = page.locator("#bill-review-status")
        check.click()
        expect(status).to_contain_text("Bill arithmetic came back incomplete.")
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_have_count(0)
        expect(page.get_by_role("button", name="Download PDF report")).to_have_count(0)
        expect(confirm).to_be_checked()
        check.click()
        expect(status).to_have_text("Bill arithmetic is ready below.")
        expect(page.get_by_text("Entered item total: ₹20.00")).to_be_visible()
        expect(page.get_by_role("button", name="Download PDF report")).to_be_visible()
        assert len(attempts) == 2 and attempts[0] == attempts[1]
        browser.close()


@pytest.mark.parametrize(
    "mismatch",
    ["description", "amount", "unit", "total", "date", "adjustment", "expected", "sum", "reconciled"]
)
def test_complete_response_must_match_confirmed_entries_before_export(base_url, mismatch):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 800})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "FICTIONAL TEST LINE 2 10.00 20.00", "requires_review": True,
        }))
        returned = []

        def stub_review(route):
            original = route.fetch()
            assert original.ok
            result = original.json()
            if not returned:
                if mismatch == "description":
                    result["lines"][0]["description"] = "DIFFERENT FICTIONAL LINE"
                if mismatch == "amount":
                    result["lines"][0]["amount"] = "21.00"
                if mismatch == "unit":
                    result["lines"][0]["billing_unit"] = "individual"
                if mismatch == "total":
                    result["printed_total"] = "25.00"
                if mismatch == "date":
                    result["bill_date"] = "2026-12-04"
                if mismatch == "adjustment":
                    result["adjustments"]["discount"] = "-3.00"
                if mismatch == "expected":
                    result["lines"][0]["expected_amount"] = "21.00"
                if mismatch == "sum":
                    result["total"] = "21.00"
                if mismatch == "reconciled":
                    result["reconciled_difference"] = "1.00"
            returned.append(route.request.post_data_json)
            route.fulfill(response=original, json=result)

        page.route("**/api/v1/bill-reviews", stub_review)
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        page.get_by_label("Billing unit as printed").select_option("pack")
        page.get_by_label("Amount", exact=True).fill("020.0")
        confirm = page.get_by_label("I checked this item against the photo")
        confirm.check()
        page.get_by_label("Printed bill date", exact=True).fill("2026-12-03")
        page.get_by_label("I checked the printed date against the bill").check()
        page.get_by_label("Printed bill total", exact=True).fill("19")
        page.get_by_label("I checked the printed total against the photo").check()
        page.get_by_text("Add printed bill adjustments", exact=True).click()
        page.get_by_label("Printed discount", exact=True).fill("02.0")
        page.get_by_label("I checked these adjustments against the photo").check()
        status = page.locator("#bill-review-status")
        check = page.get_by_role("button", name="Check confirmed items")
        pdf = page.get_by_role("button", name="Download PDF report")
        check.click()
        expect(status).to_contain_text("Check confirmed items again.")
        expect(pdf).to_have_count(0)
        expect(confirm).to_be_checked()
        check.click()
        expect(pdf).to_be_enabled()
        expect(page.get_by_text("Entered item total: ₹20.00")).to_be_visible()
        assert len(returned) == 2 and returned[0] == returned[1]
        browser.close()

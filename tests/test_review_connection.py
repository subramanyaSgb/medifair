"""Announce bill-review connection errors beside the button and preserve edits."""
import base64
import os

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
